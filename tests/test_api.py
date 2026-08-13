from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.evaluator import MockEvaluator
from app.main import create_app
from app.config import Settings
from app.evaluator import AzureOpenAIEvaluator, build_evaluator


def client_for(tmp_path: Path) -> TestClient:
    app = create_app(str(tmp_path / "test.db"), evaluator=MockEvaluator())
    return TestClient(app)


def create_job(client: TestClient) -> str:
    response = client.post(
        "/jobs",
        json={
            "title": "Django Developer",
            "description": "Required: Python, Django, REST API, PostgreSQL, and Git. Minimum 2 years of relevant experience.",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_health(tmp_path: Path) -> None:
    with client_for(tmp_path) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {
            "status": "healthy",
            "database": "connected",
            "model_service": "mock",
        }


def test_job_and_application_endpoints(tmp_path: Path) -> None:
    with client_for(tmp_path) as client:
        job_id = create_job(client)
        application = client.post(
            f"/jobs/{job_id}/applications",
            json={
                "candidate_reference": "candidate-001",
                "resume": {
                    "summary": "Backend developer",
                    "skills": ["Python", "Django", "REST API", "PostgreSQL", "Git"],
                    "years_experience": 4,
                },
            },
        )
        assert application.status_code == 201
        assert application.json()["status"] == "pending"
        assert client.get("/jobs").json()[0]["application_count"] == 1
        assert len(client.get(f"/jobs/{job_id}/applications").json()) == 1


def test_evaluation_response_contract(tmp_path: Path) -> None:
    with client_for(tmp_path) as client:
        job_id = create_job(client)
        resumes = [
            {
                "candidate_reference": "strong",
                "resume": {
                    "summary": "Django developer with 4 years of experience",
                    "skills": ["Python", "Django", "REST API", "PostgreSQL", "Git"],
                },
            },
            {
                "candidate_reference": "weak",
                "resume": {"summary": "Office administrator", "skills": ["Excel"]},
            },
        ]
        application_ids = []
        for resume in resumes:
            response = client.post(f"/jobs/{job_id}/applications", json=resume)
            assert response.status_code == 201
            application_ids.append(response.json()["id"])

        evaluation = client.post(f"/jobs/{job_id}/evaluate")
        assert evaluation.status_code == 200, evaluation.text
        body = evaluation.json()
        assert body["status"] == "completed"
        assert body["total_applications"] == 2
        assert body["processed_applications"] == 2
        assert len(body["results"]) == 2
        assert {result["application_id"] for result in body["results"]} == set(application_ids)
        for result in body["results"]:
            assert result["flag"] in {"approve", "reject"}
            assert 0 <= result["score"] <= 100
            assert 0 <= result["confidence"] <= 1
            if result["flag"] == "approve":
                assert result["improve"] is None
            else:
                assert result["improve"]["items"]

        run_id = body["run_id"]
        assert client.get(f"/evaluation-runs/{run_id}").json()["status"] == "completed"
        assert client.get(f"/evaluation-runs/{run_id}/results").json() == body


def test_evaluation_requires_applications(tmp_path: Path) -> None:
    with client_for(tmp_path) as client:
        job_id = create_job(client)
        response = client.post(f"/jobs/{job_id}/evaluate")
        assert response.status_code == 400
        assert response.json()["detail"] == "The job has no applications to evaluate"


def test_duplicate_candidate_reference_is_rejected_for_same_job(tmp_path: Path) -> None:
    with client_for(tmp_path) as client:
        job_id = create_job(client)
        payload = {
            "candidate_reference": "candidate-duplicate",
            "resume": {"summary": "Python developer", "skills": ["Python"]},
        }
        first = client.post(f"/jobs/{job_id}/applications", json=payload)
        second = client.post(f"/jobs/{job_id}/applications", json=payload)

        assert first.status_code == 201
        assert second.status_code == 409
        assert second.json() == {
            "detail": "An application with this candidate_reference already exists for this job"
        }
        assert len(client.get(f"/jobs/{job_id}/applications").json()) == 1


def test_same_candidate_reference_can_apply_to_different_jobs(tmp_path: Path) -> None:
    with client_for(tmp_path) as client:
        first_job = create_job(client)
        second_job = create_job(client)
        payload = {
            "candidate_reference": "candidate-shared",
            "resume": {"summary": "Python developer", "skills": ["Python"]},
        }

        assert client.post(f"/jobs/{first_job}/applications", json=payload).status_code == 201
        assert client.post(f"/jobs/{second_job}/applications", json=payload).status_code == 201


def test_run_accepts_full_resume_and_repeats_with_unique_correlated_run_ids(tmp_path: Path) -> None:
    app = create_app(str(tmp_path / "test.db"), evaluator=MockEvaluator())
    app.state.service.log_dir = str(tmp_path / "logs")
    payload = {
        "job": {
            "title": "Python Backend Developer",
            "description": "Required: Python, FastAPI, PostgreSQL, Git, and two years of backend experience.",
        },
        "candidate": {
            "candidate_name": "Ada Candidate",
            "resume": "Python backend developer with four years using FastAPI, PostgreSQL, and Git.",
        },
    }
    with TestClient(app) as client:
        first = client.post("/run", json=payload)
        second = client.post("/run", json=payload)
    assert first.status_code == second.status_code == 200
    assert first.json()["run_id"] != second.json()["run_id"]
    assert first.json()["results"][0]["flag"] in {"approve", "reject"}
    assert first.json()["results"][0]["result_description"]
    assert first.json()["tools_used"] == ["evaluator.evaluate"]

    rows = [json.loads(line) for line in (tmp_path / "logs" / "cv-agent.jsonl").read_text().splitlines()]
    required = {"run_id", "event_id", "session_id", "agent_id", "event_type", "timestamp", "tool_name", "tool_call_id", "step_order", "action", "data_accessed", "human_approval_required", "human_approval_result", "latency_ms", "error_code"}
    assert all(required <= set(row) for row in rows)
    assert len({row["event_id"] for row in rows}) == len(rows)
    assert {row["run_id"] for row in rows} == {first.json()["run_id"], second.json()["run_id"]}


def test_azure_mode_requires_all_configuration() -> None:
    settings = Settings(
        database_path=":memory:",
        evaluator_mode="azure_openai",
        openai_api_key=None,
        openai_model="gpt-5-mini",
        azure_openai_endpoint=None,
        azure_openai_api_key=None,
        azure_openai_api_version=None,
        azure_openai_deployment=None,
        execution_log_dir="logs",
        agent_id="cv-agent",
    )
    try:
        build_evaluator(settings)
    except RuntimeError as exc:
        assert "Missing Azure OpenAI configuration" in str(exc)
    else:
        raise AssertionError("Azure mode must not fall back to mock")


def test_azure_mode_builds_azure_evaluator() -> None:
    settings = Settings(
        database_path=":memory:",
        evaluator_mode="azure_openai",
        openai_api_key=None,
        openai_model="gpt-5-mini",
        azure_openai_endpoint="https://example.openai.azure.com/",
        azure_openai_api_key="test-key",
        azure_openai_api_version="2024-12-01-preview",
        azure_openai_deployment="gpt-5-mini",
        execution_log_dir="logs",
        agent_id="cv-agent",
    )
    assert isinstance(build_evaluator(settings), AzureOpenAIEvaluator)


def test_approved_decision_normalizes_unexpected_improvement_to_null() -> None:
    from app.schemas import EvaluationDecision

    decision = EvaluationDecision.model_validate(
        {
            "flag": "approve",
            "improve": {
                "summary": "Optional advice that must not appear for approval.",
                "items": [
                    {
                        "area": "Formatting",
                        "advice": "Keep the resume formatting concise and consistent.",
                    }
                ],
            },
            "result_description": "All mandatory requirements are demonstrated.",
            "score": 88,
            "confidence": 0.9,
        }
    )

    assert decision.flag == "approve"
    assert decision.improve is None
