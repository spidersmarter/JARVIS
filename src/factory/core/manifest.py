from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List


def _now_iso() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


@dataclass
class RunManifest:
    run_id: str
    created_at: str = field(default_factory=_now_iso)
    updated_at: str = field(default_factory=_now_iso)

    inputs: Dict[str, Any] = field(default_factory=dict)
    configs: Dict[str, Any] = field(default_factory=dict)

    steps_completed: List[str] = field(default_factory=list)
    artifacts: Dict[str, str] = field(default_factory=dict)

    status: str = "running"  # running | completed | failed
    error: str | None = None

    def mark_step(self, step_name: str) -> None:
        if step_name not in self.steps_completed:
            self.steps_completed.append(step_name)
        self.updated_at = _now_iso()

    def add_artifact(self, name: str, path: Path) -> None:
        self.artifacts[name] = str(path)
        self.updated_at = _now_iso()

    def fail(self, error: Exception) -> None:
        self.status = "failed"
        self.error = f"{type(error).__name__}: {error}"
        self.updated_at = _now_iso()

    def complete(self) -> None:
        self.status = "completed"
        self.updated_at = _now_iso()

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.to_json(), encoding="utf-8")