from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status

from app.config import get_settings
from app.database import Database
from app.evaluator import build_evaluator
from app.schemas import (
    ApplicationCreate,
    ApplicationRead,
    HealthResponse,
    JobCreate,
    JobRead,
    RunResults,
    RunRequest,
    RunStatus,
)
from app.service import DuplicateApplicationError, ResumeAgentService


def create_app(database_path: str | None = None, evaluator=None) -> FastAPI:
    settings = get_settings()
    database = Database(database_path or settings.database_path)
    database.initialize()
    selected_evaluator = evaluator or build_evaluator(settings)
    service = ResumeAgentService(database, selected_evaluator, settings.execution_log_dir, settings.agent_id)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        database.initialize()
        yield

    app = FastAPI(
        title="Resume Evaluation Agent API",
        version="1.0.0",
        description="Evaluates JSON resumes against job descriptions and returns autonomous approve/reject decisions.",
        lifespan=lifespan,
    )
    app.state.database = database
    app.state.service = service
    app.state.settings = settings

    def get_service() -> ResumeAgentService:
        return app.state.service

    def not_found(exc: KeyError) -> HTTPException:
        return HTTPException(status_code=404, detail=exc.args[0])

    @app.post("/jobs", response_model=JobRead, status_code=status.HTTP_201_CREATED, tags=["Jobs"])
    def create_job(payload: JobCreate, svc: ResumeAgentService = Depends(get_service)):
        return svc.create_job(payload)

    @app.get("/jobs", response_model=list[JobRead], tags=["Jobs"])
    def list_jobs(svc: ResumeAgentService = Depends(get_service)):
        return svc.list_jobs()

    @app.get("/jobs/{job_id}", response_model=JobRead, tags=["Jobs"])
    def get_job(job_id: str, svc: ResumeAgentService = Depends(get_service)):
        try:
            return svc.get_job(job_id)
        except KeyError as exc:
            raise not_found(exc) from exc

    @app.post(
        "/jobs/{job_id}/applications",
        response_model=ApplicationRead,
        status_code=status.HTTP_201_CREATED,
        tags=["Applications"],
    )
    def create_application(job_id: str, payload: ApplicationCreate, svc: ResumeAgentService = Depends(get_service)):
        try:
            return svc.create_application(job_id, payload)
        except DuplicateApplicationError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except KeyError as exc:
            raise not_found(exc) from exc

    @app.get("/jobs/{job_id}/applications", response_model=list[ApplicationRead], tags=["Applications"])
    def list_applications(job_id: str, svc: ResumeAgentService = Depends(get_service)):
        try:
            return svc.list_applications(job_id)
        except KeyError as exc:
            raise not_found(exc) from exc

    @app.post("/jobs/{job_id}/evaluate", response_model=RunResults, tags=["Evaluation"])
    def evaluate_job(job_id: str, svc: ResumeAgentService = Depends(get_service)):
        try:
            return svc.evaluate_job(job_id)
        except KeyError as exc:
            raise not_found(exc) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Evaluation failed: {exc}") from exc

    @app.post("/run", response_model=RunResults, tags=["Evaluation"])
    def run_once(payload: RunRequest, svc: ResumeAgentService = Depends(get_service)):
        """Evaluate one job and one full-text resume; identical requests are always accepted."""
        try:
            return svc.run_once(payload)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Evaluation failed: {exc}") from exc

    @app.get("/evaluation-runs/{run_id}", response_model=RunStatus, tags=["Evaluation"])
    def get_run(run_id: str, svc: ResumeAgentService = Depends(get_service)):
        try:
            return svc.get_run(run_id)
        except KeyError as exc:
            raise not_found(exc) from exc

    @app.get("/evaluation-runs/{run_id}/results", response_model=RunResults, tags=["Evaluation"])
    def get_run_results(run_id: str, svc: ResumeAgentService = Depends(get_service)):
        try:
            return svc.get_run_results(run_id)
        except KeyError as exc:
            raise not_found(exc) from exc

    @app.get("/health", response_model=HealthResponse, tags=["System"])
    def health():
        try:
            database.fetch_one("SELECT 1 AS ok")
            database_status = "connected"
        except Exception:
            database_status = "unavailable"
        if settings.evaluator_mode == "mock":
            model_status = "mock"
        elif settings.evaluator_mode == "openai" and settings.openai_api_key:
            model_status = "configured"
        elif settings.evaluator_mode == "azure_openai" and all(
            (
                settings.azure_openai_endpoint,
                settings.azure_openai_api_key,
                settings.azure_openai_api_version,
                settings.azure_openai_deployment,
            )
        ):
            model_status = "configured"
        else:
            model_status = "unavailable"
        overall = "healthy" if database_status == "connected" and model_status != "unavailable" else "degraded"
        return {"status": overall, "database": database_status, "model_service": model_status}

    return app


app = create_app()
