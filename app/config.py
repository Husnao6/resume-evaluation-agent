from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_path: str
    evaluator_mode: str
    openai_api_key: str | None
    openai_model: str
    azure_openai_endpoint: str | None
    azure_openai_api_key: str | None
    azure_openai_api_version: str | None
    azure_openai_deployment: str | None
    execution_log_dir: str
    agent_id: str


def get_settings() -> Settings:
    return Settings(
        database_path=os.getenv("DATABASE_PATH", "resume_agent.db"),
        evaluator_mode=os.getenv("EVALUATOR_MODE", "openai").lower(),
        openai_api_key=os.getenv("OPENAI_API_KEY") or None,
        openai_model=os.getenv("OPENAI_MODEL", "gpt-5.6-terra"),
        azure_openai_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT") or None,
        azure_openai_api_key=os.getenv("AZURE_OPENAI_API_KEY") or None,
        azure_openai_api_version=os.getenv("AZURE_OPENAI_API_VERSION") or None,
        azure_openai_deployment=os.getenv("AZURE_OPENAI_DEPLOYMENT") or None,
        execution_log_dir=os.getenv("EXECUTION_LOG_DIR", "logs"),
        agent_id=os.getenv("AGENT_ID", "cv-agent"),
    )
