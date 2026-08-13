from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod

from openai import AzureOpenAI, OpenAI

from app.config import Settings
from app.schemas import EvaluationDecision, ImprovementAdvice, ImprovementItem


SYSTEM_PROMPT = """
You are an autonomous HR resume-screening agent. Evaluate one JSON resume against one job description.

Decision policy:
1. Identify mandatory criteria from explicit phrases such as required, must, minimum, essential, or equivalent language. Also treat qualifications that are unambiguously essential to perform the named role as mandatory, but do not invent requirements.
2. Reject when any mandatory criterion is not demonstrated in the resume. Missing information means not demonstrated.
3. Approve only when every mandatory criterion is demonstrated and the total score is at least 70/100.
4. Score weights: mandatory qualifications 60 points, relevant experience 20, preferred qualifications 10, and quality/specificity of resume evidence 10.
5. Experience: award full credit when the stated relevant duration meets or exceeds the requirement. Award proportional credit below it, but reject if the duration is mandatory. Do not infer duration from vague statements.
6. Evaluate only job-related evidence. Ignore names, contact details, photographs, age, gender, race, ethnicity, religion, nationality, marital/family status, disability, health, and other protected or sensitive traits.
7. Do not reward keyword repetition. Require contextual evidence from work, projects, education, or certifications.
8. For rejection, provide specific, truthful, actionable CV-improvement advice. Never advise fabricating experience.
9. confidence measures how complete and unambiguous the supplied evidence is, not how strongly you prefer the candidate.
10. The model makes the final approve/reject decision. Return only the requested structured result.
""".strip()


class Evaluator(ABC):
    @abstractmethod
    def evaluate(self, job_title: str, job_description: str, resume: str | dict) -> EvaluationDecision:
        raise NotImplementedError


class OpenAIEvaluator(Evaluator):
    def __init__(self, settings: Settings) -> None:
        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is required when EVALUATOR_MODE=openai")
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.openai_model

    def evaluate(self, job_title: str, job_description: str, resume: str | dict) -> EvaluationDecision:
        response = self.client.responses.parse(
            model=self.model,
            input=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "job": {"title": job_title, "description": job_description},
                            "resume": resume,
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
            text_format=EvaluationDecision,
        )
        if response.output_parsed is None:
            raise RuntimeError("The model did not return a parsed evaluation")
        return response.output_parsed


class AzureOpenAIEvaluator(Evaluator):
    def __init__(self, settings: Settings) -> None:
        required = {
            "AZURE_OPENAI_ENDPOINT": settings.azure_openai_endpoint,
            "AZURE_OPENAI_API_KEY": settings.azure_openai_api_key,
            "AZURE_OPENAI_API_VERSION": settings.azure_openai_api_version,
            "AZURE_OPENAI_DEPLOYMENT": settings.azure_openai_deployment,
        }
        missing = [name for name, value in required.items() if not value]
        if missing:
            raise RuntimeError(
                "Missing Azure OpenAI configuration: " + ", ".join(missing)
            )
        self.client = AzureOpenAI(
            api_key=settings.azure_openai_api_key,
            azure_endpoint=settings.azure_openai_endpoint,
            api_version=settings.azure_openai_api_version,
            timeout=180.0,
            max_retries=2,
        )
        self.deployment = settings.azure_openai_deployment

    def evaluate(self, job_title: str, job_description: str, resume: str | dict) -> EvaluationDecision:
        response = self.client.responses.parse(
            model=self.deployment,
            input=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "job": {"title": job_title, "description": job_description},
                            "resume": resume,
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
            text_format=EvaluationDecision,
        )
        if response.output_parsed is None:
            raise RuntimeError("Azure OpenAI did not return a parsed evaluation")
        return response.output_parsed


class MockEvaluator(Evaluator):
    """Deterministic evaluator for local development and automated tests only."""

    STOP_WORDS = {
        "and", "the", "with", "for", "that", "this", "from", "are", "you", "our", "will",
        "have", "has", "job", "role", "work", "years", "experience", "required", "preferred",
    }

    def evaluate(self, job_title: str, job_description: str, resume: str | dict) -> EvaluationDecision:
        job_text = f"{job_title} {job_description}".lower()
        resume_text = (resume if isinstance(resume, str) else json.dumps(resume, ensure_ascii=False)).lower()
        keywords = {
            word for word in re.findall(r"[a-z][a-z0-9.+#-]{2,}", job_text)
            if word not in self.STOP_WORDS
        }
        matched = sorted(word for word in keywords if word in resume_text)
        missing = sorted(keywords - set(matched))
        ratio = len(matched) / max(len(keywords), 1)
        score = min(100, round(25 + ratio * 75))
        approved = score >= 70
        if approved:
            return EvaluationDecision(
                flag="approve",
                improve=None,
                result_description="The resume demonstrates sufficient job-related evidence for the role under the mock evaluation policy.",
                score=score,
                confidence=round(min(0.95, 0.65 + ratio * 0.3), 2),
            )
        areas = missing[:3] or ["job-related evidence"]
        return EvaluationDecision(
            flag="reject",
            improve=ImprovementAdvice(
                summary="The resume does not demonstrate enough of the role's required evidence.",
                items=[
                    ImprovementItem(
                        area=area,
                        advice=f"Add a truthful project or work example demonstrating {area}, including scope, duration, and measurable results.",
                    )
                    for area in areas
                ],
            ),
            result_description="The available resume evidence does not meet the minimum 70-point approval threshold under the mock policy.",
            score=score,
            confidence=round(min(0.9, 0.6 + abs(70 - score) / 100), 2),
        )


def build_evaluator(settings: Settings) -> Evaluator:
    if settings.evaluator_mode == "mock":
        return MockEvaluator()
    if settings.evaluator_mode == "openai":
        return OpenAIEvaluator(settings)
    if settings.evaluator_mode == "azure_openai":
        return AzureOpenAIEvaluator(settings)
    raise RuntimeError("EVALUATOR_MODE must be 'openai', 'azure_openai', or 'mock'")
