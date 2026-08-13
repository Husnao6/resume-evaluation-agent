from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class JobCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=20)


class JobRead(JobCreate):
    id: str
    status: Literal["active", "archived"]
    application_count: int = 0
    created_at: datetime


class ApplicationCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    candidate_name: str | None = Field(default=None, min_length=1, max_length=200)
    candidate_reference: str | None = Field(default=None, min_length=1, max_length=200)
    resume: str | dict[str, Any] = Field(
        description="The full resume as plain text, or a backwards-compatible JSON resume object."
    )


class ApplicationRead(BaseModel):
    id: str
    job_id: str
    candidate_reference: str | None
    resume: str | dict[str, Any]
    status: Literal["pending", "evaluated"]
    created_at: datetime


class ImprovementItem(BaseModel):
    area: str = Field(min_length=2, max_length=100)
    advice: str = Field(min_length=10, max_length=600)


class ImprovementAdvice(BaseModel):
    summary: str = Field(min_length=10, max_length=600)
    items: list[ImprovementItem] = Field(min_length=1, max_length=6)


class EvaluationDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    flag: Literal["approve", "reject"]
    improve: ImprovementAdvice | None
    result_description: str = Field(min_length=10, max_length=1200)
    score: int = Field(ge=0, le=100)
    confidence: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def validate_improvement(self) -> "EvaluationDecision":
        # Structured-output providers can occasionally populate optional
        # advice despite an approve decision. Normalize it to the public API
        # contract instead of failing an otherwise valid real-model run.
        if self.flag == "approve" and self.improve is not None:
            self.improve = None
        if self.flag == "reject" and self.improve is None:
            raise ValueError("improve is required for rejected applications")
        if self.flag == "approve" and self.score < 70:
            raise ValueError("approved applications must score at least 70")
        return self


class EvaluationResult(EvaluationDecision):
    application_id: str


class RunStatus(BaseModel):
    run_id: str
    job_id: str
    status: Literal["queued", "processing", "completed", "failed"]
    total_applications: int
    processed_applications: int
    created_at: datetime
    completed_at: datetime | None
    error: str | None = None


class RunResults(BaseModel):
    run_id: str
    status: Literal["queued", "processing", "completed", "failed"]
    total_applications: int
    processed_applications: int
    results: list[EvaluationResult]
    tools_used: list[str] = Field(default_factory=list)


class RunCandidate(BaseModel):
    candidate_name: str = Field(min_length=1, max_length=200)
    candidate_reference: str | None = Field(default=None, min_length=1, max_length=200)
    resume: str | dict[str, Any] = Field(description="The candidate's complete resume text.")


class RunRequest(BaseModel):
    job: JobCreate
    candidate: RunCandidate


class HealthResponse(BaseModel):
    status: Literal["healthy", "degraded"]
    database: Literal["connected", "unavailable"]
    model_service: Literal["configured", "mock", "unavailable"]
