from __future__ import annotations
from pathlib import Path
import json
from factory.core.paths import RunPaths
from factory.core.types import RufusData


def lock_inputs(run_paths: RunPaths, rufus_path: Path, rufus: RufusData, configs: dict) -> None:
    (run_paths.lock / "RUFUS.md").write_text(rufus_path.read_text(encoding="utf-8"), encoding="utf-8")
    (run_paths.lock / "rufus.json").write_text(rufus.model_dump_json(indent=2), encoding="utf-8")
    (run_paths.lock / "configs.json").write_text(json.dumps(configs, indent=2), encoding="utf-8")