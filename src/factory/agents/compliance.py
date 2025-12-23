from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from factory.core.errors import LLMError


@dataclass
class ComplianceResult:
    passed: bool
    issues: List[Dict[str, Any]]
    rewrite_requests: List[Dict[str, str]]


def run_compliance_review(
    *,
    llm: Any,
    model_cfg: Dict[str, Any],
    system_prompt: str,
    compliance_prompt_tmpl: str,
    rules: list[str],
    chapter_md: str,
) -> ComplianceResult:
    """
    Chiama l'LLM come compliance checker e ritorna un risultato strutturato.
    `llm` qui è compatibile col tuo OllamaClient attuale (llm.generate(...)).
    """
    prompt = compliance_prompt_tmpl.format(
        RULES="\n".join(f"- {r}" for r in rules) if rules else "(none)",
        CHAPTER_MD=chapter_md,
    )

    try:
        raw = llm.generate(
            model=model_cfg["name"],
            prompt=prompt,
            system=system_prompt,
            temperature=float(model_cfg.get("temperature", 0.2)),
            top_p=float(model_cfg.get("top_p", 0.9)),
        )
    except Exception as e:
        raise LLMError(f"Compliance LLM call failed: {e}") from e

    try:
        data = json.loads(raw)
    except Exception as e:
        raise LLMError(f"Compliance output is not valid JSON. Raw: {raw[:3000]}") from e

    return ComplianceResult(
        passed=bool(data.get("passed", False)),
        issues=list(data.get("issues", [])) if isinstance(data.get("issues", []), list) else [],
        rewrite_requests=list(data.get("rewrite_requests", []))
        if isinstance(data.get("rewrite_requests", []), list)
        else [],
    )