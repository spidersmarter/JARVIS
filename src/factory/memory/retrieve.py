from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from factory.memory.index import tokenize


@dataclass
class RetrievedChunk:
    score: float
    text: str
    meta: Dict[str, Any]


def _parse_meta(meta_json: Optional[str]) -> Dict[str, Any]:
    if not meta_json:
        return {}
    try:
        return json.loads(meta_json)
    except Exception:
        return {}


def score_overlap(query_tokens: list[str], chunk_text: str) -> float:
    """
    Simple lexical overlap scoring. Good enough for rules/examples retrieval.
    """
    if not query_tokens:
        return 0.0
    chunk_tokens = tokenize(chunk_text)
    if not chunk_tokens:
        return 0.0

    chunk_set = set(chunk_tokens)
    hits = sum(1 for t in query_tokens if t in chunk_set)

    # Bonus: favor shorter chunks slightly when same hits (more “dense”)
    density = hits / max(1, len(chunk_tokens))
    return float(hits) + 0.5 * float(density)


def retrieve_top_k(
    *,
    store: Any,
    query: str,
    k: int = 6,
    doc_types: Optional[List[str]] = None,
    sources: Optional[List[str]] = None,
) -> List[RetrievedChunk]:
    """
    store is MemoryStore (duck-typed): must expose iter_chunks().
    """
    q_tokens = tokenize(query)
    if not q_tokens:
        return []

    out: list[RetrievedChunk] = []
    for row in store.iter_chunks():
        if doc_types and row["doc_type"] not in doc_types:
            continue
        if sources and row["source"] not in sources:
            continue

        text = str(row["text"])
        s = score_overlap(q_tokens, text)
        if s <= 0:
            continue

        meta = {
            "doc_id": row["doc_id"],
            "chunk_id": row["id"],
            "chunk_index": row["chunk_index"],
            "source": row["source"],
            "doc_type": row["doc_type"],
            "path": row["path"],
            "title": row["title"],
        }
        meta.update(_parse_meta(row["meta_json"]))

        out.append(RetrievedChunk(score=s, text=text, meta=meta))

    out.sort(key=lambda r: r.score, reverse=True)
    return out[:k]


def format_context(chunks: List[RetrievedChunk], *, max_chars: int = 6000) -> str:
    """
    Builds a context block to prepend/append in prompts.
    """
    parts: list[str] = []
    used = 0

    for c in chunks:
        header = f"[{c.meta.get('doc_type')} | {c.meta.get('title')} | score={c.score:.2f}]"
        block = header + "\n" + c.text.strip() + "\n"
        if used + len(block) > max_chars:
            break
        parts.append(block)
        used += len(block)

    return "\n".join(parts).strip()