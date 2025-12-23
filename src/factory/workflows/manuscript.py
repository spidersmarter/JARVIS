from __future__ import annotations
from pathlib import Path
import json
from factory.llm.ollama_client import OllamaClient
from factory.core.types import ProjectSpec, ChapterSpec


def write_chapter(
    llm: OllamaClient,
    model_cfg: dict,
    system_prompt: str,
    chapter_prompt_tmpl: str,
    project: ProjectSpec,
    ch: ChapterSpec,
) -> str:
    prompt = chapter_prompt_tmpl.format(
        RULES="\n".join(f"- {r}" for r in project.rules),
        PROJECT_JSON=project.model_dump_json(indent=2),
        CHAPTER_SPEC_JSON=ch.model_dump_json(indent=2),
    )
    return llm.generate(
        model=model_cfg["name"],
        prompt=prompt,
        system=system_prompt,
        temperature=model_cfg.get("temperature", 0.6),
        top_p=model_cfg.get("top_p", 0.9),
    )


def assemble_book_md(chapter_files: list[Path]) -> str:
    parts = []
    for p in chapter_files:
        parts.append(p.read_text(encoding="utf-8").strip())
    return "\n\n---\n\n".join(parts) + "\n"