from __future__ import annotations
from pathlib import Path
import json
from factory.llm.ollama_client import OllamaClient


def compile_template(
    llm: OllamaClient,
    model_cfg: dict,
    system_prompt: str,
    fill_template_prompt_tmpl: str,
    template_md: str,
    rules: list[str],
    rufus_json: dict,
) -> str:
    prompt = fill_template_prompt_tmpl.format(
        RULES="\n".join(f"- {r}" for r in rules),
        RUFUS_JSON=json.dumps(rufus_json, indent=2),
    )
    # includiamo TEMPLATE.md come "append" per farlo compilare in output
    prompt = prompt + "\n\n---\nTEMPLATE.md (to fill):\n\n" + template_md

    return llm.generate(
        model=model_cfg["name"],
        prompt=prompt,
        system=system_prompt,
        temperature=model_cfg.get("temperature", 0.6),
        top_p=model_cfg.get("top_p", 0.9),
    )