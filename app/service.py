from __future__ import annotations

import json
import sqlite3
from uuid import uuid4

from app.database import Database, utc_now
from app.evaluator import Evaluator
from app.schemas import ApplicationCreate, EvaluationResult, JobCreate, RunResults, RunStatus


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:12]}"


class DuplicateApplicationError(ValueError):
    """Raised when a candidate reference already exists for the same job."""


class ResumeAgentService:
    def __init__(self, database: Database, evaluator: Evaluator) -> None:
        self.database = database
        self.evaluator = evaluator

    def create_job(self, payload: JobCreate) -> dict:
        job_id = new_id("job")
        created_at = utc_now()
        self.database.execute(
            "INSERT INTO jobs (id, title, description, status, created_at) VALUES (?, ?, ?, 'active', ?)",
            (job_id, payload.title, payload.description, created_at),
        )
        return self.get_job(job_id)

    def list_jobs(self) -> list[dict]:
        return self.database.fetch_all(
            """
            SELECT j.*, COUNT(a.id) AS application_count
            FROM jobs j LEFT JOIN applications a ON a.job_id = j.id
            GROUP BY j.id ORDER BY j.created_at DESC
            """
        )

    def get_job(self, job_id: str) -> dict:
        job = self.database.fetch_one(
            """
            SELECT j.*, COUNT(a.id) AS application_count
            FROM jobs j LEFT JOIN applications a ON a.job_id = j.id
            WHERE j.id = ? GROUP BY j.id
            """,
            (job_id,),
        )
        if job is None:
            raise KeyError("Job not found")
        return job

    def create_application(self, job_id: str, payload: ApplicationCreate) -> dict:
        self.get_job(job_id)
        if payload.candidate_reference is not None:
            existing = self.database.fetch_one(
                "SELECT id FROM applications WHERE job_id = ? AND candidate_reference = ? LIMIT 1",
                (job_id, payload.candidate_reference),
            )
            if existing is not None:
                raise DuplicateApplicationError(
                    "An application with this candidate_reference already exists for this job"
                )
        application_id = new_id("app")
        created_at = utc_now()
        try:
            self.database.execute(
                """
                INSERT INTO applications (id, job_id, candidate_reference, resume_json, status, created_at)
                VALUES (?, ?, ?, ?, 'pending', ?)
                """,
                (application_id, job_id, payload.candidate_reference, json.dumps(payload.resume), created_at),
            )
        except sqlite3.IntegrityError as exc:
            if payload.candidate_reference is not None:
                raise DuplicateApplicationError(
                    "An application with this candidate_reference already exists for this job"
                ) from exc
            raise
        return self.get_application(application_id)

    def get_application(self, application_id: str) -> dict:
        row = self.database.fetch_one("SELECT * FROM applications WHERE id = ?", (application_id,))
        if row is None:
            raise KeyError("Application not found")
        return self.database.decode_application(row)

    def list_applications(self, job_id: str) -> list[dict]:
        self.get_job(job_id)
        rows = self.database.fetch_all(
            "SELECT * FROM applications WHERE job_id = ? ORDER BY created_at", (job_id,)
        )
        return [self.database.decode_application(row) for row in rows]

    def evaluate_job(self, job_id: str) -> RunResults:
        job = self.get_job(job_id)
        applications = self.list_applications(job_id)
        if not applications:
            raise ValueError("The job has no applications to evaluate")

        run_id = new_id("run")
        self.database.execute(
            """
            INSERT INTO evaluation_runs
            (id, job_id, status, total_applications, processed_applications, created_at)
            VALUES (?, ?, 'processing', ?, 0, ?)
            """,
            (run_id, job_id, len(applications), utc_now()),
        )

        try:
            for application in applications:
                decision = self.evaluator.evaluate(job["title"], job["description"], application["resume"])
                self.database.execute(
                    """
                    INSERT INTO evaluations
                    (id, run_id, application_id, flag, improve_json, result_description, score, confidence, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        new_id("eval"), run_id, application["id"], decision.flag,
                        json.dumps(decision.improve.model_dump()) if decision.improve else None,
                        decision.result_description, decision.score, decision.confidence, utc_now(),
                    ),
                )
                self.database.execute(
                    "UPDATE applications SET status = 'evaluated' WHERE id = ?", (application["id"],)
                )
                self.database.execute(
                    "UPDATE evaluation_runs SET processed_applications = processed_applications + 1 WHERE id = ?",
                    (run_id,),
                )
            self.database.execute(
                "UPDATE evaluation_runs SET status = 'completed', completed_at = ? WHERE id = ?",
                (utc_now(), run_id),
            )
        except Exception as exc:
            self.database.execute(
                "UPDATE evaluation_runs SET status = 'failed', completed_at = ?, error = ? WHERE id = ?",
                (utc_now(), str(exc)[:1000], run_id),
            )
            raise
        return self.get_run_results(run_id)

    def get_run(self, run_id: str) -> RunStatus:
        row = self.database.fetch_one("SELECT * FROM evaluation_runs WHERE id = ?", (run_id,))
        if row is None:
            raise KeyError("Evaluation run not found")
        return RunStatus(run_id=row.pop("id"), **row)

    def get_run_results(self, run_id: str) -> RunResults:
        run = self.get_run(run_id)
        rows = self.database.fetch_all(
            "SELECT application_id, flag, improve_json, result_description, score, confidence FROM evaluations WHERE run_id = ? ORDER BY created_at",
            (run_id,),
        )
        results = [EvaluationResult(**self.database.decode_evaluation(row)) for row in rows]
        return RunResults(
            run_id=run.run_id,
            status=run.status,
            total_applications=run.total_applications,
            processed_applications=run.processed_applications,
            results=results,
        )
