from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.evaluator import MockEvaluator
from app.main import create_app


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
