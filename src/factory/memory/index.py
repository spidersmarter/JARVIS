from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional, Dict, Any, List, Tuple

from factory.memory.store import MemoryStore


_WORD_RE = re.compile(r"[A-Za-z0-9']+")


def tokenize(text: str) -> list[str]:
    return [m.group(0).lower() for m in _WORD_RE.finditer(text)]


def chunk_text(text: str, *, max_chars: int = 1000, overlap: int = 150) -> list[str]:
    """
    Simple char-based chunker with overlap.
    """
    text = text.strip()
    if not text:
        return []

    chunks: list[str] = []
    i = 0
    n = len(text)

    while i < n:
        end = min(n, i + max_chars)
        chunk = text[i:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= n:
            break
        i = max(0, end - overlap)

    return chunks


@dataclass
class MemoryIndexer:
    store: MemoryStore
    default_chunk_chars: int = 1000
    default_overlap: int = 150

    def index_file(
        self,
        *,
        path: Path,
        source: str,
        doc_type: str,
        title: Optional[str] = None,
        chunk_chars: Optional[int] = None,
        overlap: Optional[int] = None,
    ) -> int:
        text = path.read_text(encoding="utf-8", errors="replace")
        return self.index_text(
            text=text,
            source=source,
            doc_type=doc_type,
            path=str(path),
            title=title or path.name,
            chunk_chars=chunk_chars,
            overlap=overlap,
        )

    def index_text(
        self,
        *,
        text: str,
        source: str,
        doc_type: str,
        path: Optional[str] = None,
        title: Optional[str] = None,
        chunk_chars: Optional[int] = None,
        overlap: Optional[int] = None,
    ) -> int:
        doc_id = self.store.upsert_document(source=source, doc_type=doc_type, path=path, title=title)

        # re-index: remove old chunks
        self.store.clear_document_chunks(doc_id)

        chunks = chunk_text(
            text,
            max_chars=chunk_chars or self.default_chunk_chars,
            overlap=overlap or self.default_overlap,
        )

        meta_jsons: list[str] = []
        for idx, c in enumerate(chunks):
            meta = {
                "chunk_index": idx,
                "word_count": len(tokenize(c)),
            }
            meta_jsons.append(json.dumps(meta))

        self.store.add_chunks(doc_id=doc_id, texts=chunks, meta_jsons=meta_jsons)
        return doc_id

    def index_kb(
        self,
        *,
        project_root: Path,
        include_examples: bool = True,
        include_rules: bool = True,
    ) -> list[int]:
        """
        Index kb/rules/*.txt and kb/examples/*.md
        """
        indexed: list[int] = []
        kb_dir = project_root / "kb"

        if include_rules:
            rules_dir = kb_dir / "rules"
            if rules_dir.exists():
                for p in sorted(rules_dir.glob("*.txt")):
                    indexed.append(
                        self.index_file(
                            path=p,
                            source="kb_rules",
                            doc_type="rules",
                            title=p.stem,
                        )
                    )

        if include_examples:
            ex_dir = kb_dir / "examples"
            if ex_dir.exists():
                for p in sorted(ex_dir.glob("*.md")):
                    indexed.append(
                        self.index_file(
                            path=p,
                            source="kb_examples",
                            doc_type="example",
                            title=p.stem,
                            chunk_chars=1400,  # examples possono essere più lunghi
                            overlap=200,
                        )
                    )

        return indexed