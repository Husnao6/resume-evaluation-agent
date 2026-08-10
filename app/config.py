from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_path: str
    evaluator_mode: str
    openai_api_key: str | None
    openai_model: str


def get_settings() -> Settings:
    return Settings(
        database_path=os.getenv("DATABASE_PATH", "resume_agent.db"),
        evaluator_mode=os.getenv("EVALUATOR_MODE", "openai").lower(),
        openai_api_key=os.getenv("OPENAI_API_KEY") or None,
        openai_model=os.getenv("OPENAI_MODEL", "gpt-5.6-terra"),
    )
