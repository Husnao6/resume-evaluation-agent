from __future__ import annotations

import json
import threading
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4


class ExecutionTrace:
    _lock = threading.Lock()

    def __init__(self, output_dir: str, agent_id: str, run_id: str) -> None:
        self.run_id = run_id
        self.agent_id = agent_id
        self.path = Path(output_dir).resolve() / f"{agent_id}.jsonl"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.step = 0

    def emit(self, event_type: str, action: str, *, tool_name: str | None = None,
             tool_call_id: str | None = None, data_accessed: list[str] | None = None,
             human_approval_required: bool = False, human_approval_result: str | None = None,
             latency_ms: int = 0, error_code: str | None = None) -> None:
        self.step += 1
        row = {
            "run_id": self.run_id,
            "event_id": f"evt_{uuid4().hex}",
            "session_id": self.run_id,
            "agent_id": self.agent_id,
            "event_type": event_type,
            "timestamp": datetime.now(UTC).isoformat(),
            "tool_name": tool_name,
            "tool_call_id": tool_call_id,
            "step_order": self.step,
            "action": action,
            "data_accessed": data_accessed or [],
            "human_approval_required": human_approval_required,
            "human_approval_result": human_approval_result,
            "latency_ms": max(0, round(latency_ms)),
            "error_code": error_code,
        }
        with self._lock, self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
