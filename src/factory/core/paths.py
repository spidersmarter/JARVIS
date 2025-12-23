from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RunPaths:
    root: Path
    lock: Path
    state: Path
    artifacts_intermediate: Path
    artifacts_manuscript: Path
    artifacts_final: Path
    reports: Path
    logs: Path

    @staticmethod
    def for_run(base_runs_dir: Path, run_id: str) -> "RunPaths":
        root = base_runs_dir / run_id
        return RunPaths(
            root=root,
            lock=root / "lock",
            state=root / "state",
            artifacts_intermediate=root / "artifacts" / "intermediate",
            artifacts_manuscript=root / "artifacts" / "manuscript",
            artifacts_final=root / "artifacts" / "final",
            reports=root / "reports",
            logs=root / "logs",
        )

    def mkdirs(self) -> None:
        for p in [
            self.root, self.lock, self.state,
            self.artifacts_intermediate, self.artifacts_manuscript,
            self.artifacts_final, self.reports, self.logs
        ]:
            p.mkdir(parents=True, exist_ok=True)