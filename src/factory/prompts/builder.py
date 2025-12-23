from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, List

from factory.memory.store import MemoryStore
from factory.memory.retrieve import retrieve_top_k, format_context


def _read_text_or_fail(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Missing prompt file: {path}")
    return path.read_text(encoding="utf-8")


@dataclass
class PromptBuilder:
    """
    Centralizza:
    - loading prompt files (da prompt_root + prompts.yaml)
    - hard-check di prompt required
    - retrieval per task (memory -> context block)
    - composizione prompt finale (context + base prompt)
    """
    project_root: Path
    prompt_root: Path
    cfg_prompts: Dict[str, Any]
    store: MemoryStore

    def assert_required_prompt_files(self) -> None:
        required = [
            self.project_root / "src" / "factory" / "prompts" / "system" / "compliance_system.txt",
            self.project_root / "src" / "factory" / "prompts" / "workflows" / "write_practice_tests.txt",
            self.project_root / "src" / "factory" / "prompts" / "workflows" / "build_listing.txt",
            self.project_root / "src" / "factory" / "prompts" / "agents" / "orchestrator.txt",
            self.project_root / "src" / "factory" / "prompts" / "agents" / "compliance.txt",
        ]
        missing = [p for p in required if not p.exists()]
        if missing:
            raise FileNotFoundError("Missing required prompt files:\n" + "\n".join(str(p) for p in missing))

    def load(self, key: str) -> str:
        """
        Carica prompt tramite cfg_prompts["prompts"][key]
        Esempio: key="system" -> prompts/system/jarvis_system.txt
        """
        rel = self.cfg_prompts["prompts"][key]
        return _read_text_or_fail(self.prompt_root / rel)

    def load_direct(self, rel_path: str) -> str:
        """
        Carica prompt passando path relativo a prompt_root.
        Esempio: "prompts/agents/reviewer.txt"
        """
        return _read_text_or_fail(self.prompt_root / rel_path)

    def context(self, *, query: str, k: int = 6, max_chars: int = 6000) -> str:
        chunks = retrieve_top_k(store=self.store, query=query, k=k)
        ctx = format_context(chunks, max_chars=max_chars)
        if not ctx:
            return ""
        return "## REFERENCE CONTEXT (Rules/Manual/Examples)\n" + ctx + "\n\n"

    def compose(self, *, base_prompt: str, ctx: str) -> str:
        return (ctx + base_prompt) if ctx else base_prompt

    def task_prompt(self, *, key: str, ctx_query: Optional[str] = None, k: int = 6) -> str:
        """
        Shortcut: load prompt by key and optionally prepend retrieval context.
        """
        base = self.load(key)
        if not ctx_query:
            return base
        return self.compose(base_prompt=base, ctx=self.context(query=ctx_query, k=k))