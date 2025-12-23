from __future__ import annotations

import argparse
from pathlib import Path

from factory.agents.orchestrator import run_end_to_end


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="jarvis")
    sub = p.add_subparsers(dest="cmd", required=True)

    run = sub.add_parser("run", help="Run end-to-end pipeline (RUFUS -> DOCX/PDF)")
    run.add_argument("--project-root", type=str, default=".", help="Project root folder")
    run.add_argument("--rufus", type=str, required=True, help="Path to compiled RUFUS.md")
    run.add_argument("--run-id", type=str, required=True, help="Run id (e.g., v1_shsat_001)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.cmd == "run":
        project_root = Path(args.project_root).resolve()
        rufus_path = Path(args.rufus).resolve()
        run_id = str(args.run_id)

        out = run_end_to_end(project_root=project_root, rufus_path=rufus_path, run_id=run_id)
        print(f"[JARVIS] done. book.md at: {out}")
        return 0

    return 1