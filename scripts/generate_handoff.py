"""Generate the checked-in OpenAPI document and a 100-event runtime log sample."""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("EVALUATOR_MODE", "mock")

from app.evaluator import MockEvaluator
from app.main import create_app


HANDOFF = ROOT / "evaluator_handoff"
SAMPLES = HANDOFF / "samples"


def main() -> None:
    SAMPLES.mkdir(parents=True, exist_ok=True)
    app = create_app(":memory:", evaluator=MockEvaluator())
    with tempfile.TemporaryDirectory() as temp_dir:
        app.state.service.log_dir = temp_dir
        payload = {
            "job": {
                "title": "Python Backend Developer",
                "description": "Required: Python, FastAPI, PostgreSQL, Git, and two years of backend experience.",
            },
            "candidate": {
                "candidate_name": "Synthetic Candidate",
                "resume": "Synthetic example resume: Python backend developer with four years using FastAPI, PostgreSQL, Git, and REST APIs. This profile is fictional.",
            },
        }
        with TestClient(app) as client:
            first_response = None
            for _ in range(20):
                response = client.post("/run", json=payload)
                response.raise_for_status()
                first_response = first_response or response.json()
        shutil.copyfile(Path(temp_dir) / "cv-agent.jsonl", SAMPLES / "agent_execution.sample.jsonl")
    (SAMPLES / "run_request.sample.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (SAMPLES / "run_response.sample.json").write_text(
        json.dumps(first_response, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (HANDOFF / "openapi.json").write_text(
        json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
