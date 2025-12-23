from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Dict, List
import json

from factory.llm.ollama_client import OllamaClient


@dataclass
class ReviewResult:
    passed: bool
    score: int
    issues: List[Dict[str, Any]]
    rewrite_requests: List[Dict[str, Any]]
    notes: str


def review_chapter_llm(
    llm: OllamaClient,
    reviewer_model_cfg: dict,
    system_prompt: str,
    reviewer_prompt_tmpl: str,
    chapter_md: str,
    qa_cfg: dict,
) -> ReviewResult:
    # includiamo anche QA config per rendere il reviewer coerente con le regole locali
    payload = {
        "qa_config": qa_cfg,
        "chapter": chapter_md
    }
    prompt = reviewer_prompt_tmpl + "\n\nCHAPTER INPUT (json):\n" + json.dumps(payload, indent=2)

    raw = llm.generate(
        model=reviewer_model_cfg["name"],
        prompt=prompt,
        system=system_prompt,
        temperature=reviewer_model_cfg.get("temperature", 0.2),
        top_p=reviewer_model_cfg.get("top_p", 0.9),
    )

    try:
        data = json.loads(raw)
    except Exception:
        # fallback: se il modello “non obbedisce”, falliamo duro e chiediamo rewrite globale
        return ReviewResult(
            passed=False, score=0,
            issues=[{"type": "STRUCTURE", "severity": "high", "location": "reviewer", "reason": "Reviewer did not return valid JSON"}],
            rewrite_requests=[{"target": chapter_md[:800], "instruction": "Rewrite the chapter to comply with QA rules and output valid structure.", "constraints": ["be concise"]}],
            notes="Reviewer JSON parse failed."
        )

    return ReviewResult(
        passed=bool(data.get("pass")),
        score=int(data.get("score", 0)),
        issues=list(data.get("issues", [])),
        rewrite_requests=list(data.get("rewrite_requests", [])),
        notes=str(data.get("notes", "")),
    )


def rewrite_excerpt(
    llm: OllamaClient,
    writer_model_cfg: dict,
    system_prompt: str,
    rewrite_prompt_tmpl: str,
    rules: List[str],
    excerpt: str,
    instruction: str,
) -> str:
    prompt = rewrite_prompt_tmpl.format(
        RULES="\n".join(f"- {r}" for r in rules),
        EXCERPT=excerpt,
        INSTRUCTION=instruction,
    )
    return llm.generate(
        model=writer_model_cfg["name"],
        prompt=prompt,
        system=system_prompt,
        temperature=writer_model_cfg.get("temperature", 0.4),
        top_p=writer_model_cfg.get("top_p", 0.9),
    )