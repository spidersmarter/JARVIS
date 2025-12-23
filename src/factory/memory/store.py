from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Iterable, Any


SCHEMA_SQL = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source TEXT NOT NULL,
  doc_type TEXT NOT NULL,
  path TEXT,
  title TEXT,
  created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS chunks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  doc_id INTEGER NOT NULL,
  chunk_index INTEGER NOT NULL,
  text TEXT NOT NULL,
  tokens INTEGER NOT NULL DEFAULT 0,
  meta_json TEXT,
  created_at TEXT DEFAULT (datetime('now')),
  FOREIGN KEY(doc_id) REFERENCES documents(id)
);

CREATE INDEX IF NOT EXISTS idx_chunks_doc_id ON chunks(doc_id);
CREATE INDEX IF NOT EXISTS idx_documents_source ON documents(source);
"""


@dataclass
class MemoryStore:
    db_path: Path

    def __post_init__(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.executescript(SCHEMA_SQL)

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path))
        con.row_factory = sqlite3.Row
        return con

    def upsert_document(
        self,
        *,
        source: str,
        doc_type: str,
        path: Optional[str] = None,
        title: Optional[str] = None,
    ) -> int:
        """
        Very simple upsert: (source, doc_type, path) uniqueness not enforced in DB,
        but we treat identical triple as same doc.
        """
        with self._connect() as con:
            row = con.execute(
                "SELECT id FROM documents WHERE source=? AND doc_type=? AND COALESCE(path,'')=COALESCE(?, '')",
                (source, doc_type, path),
            ).fetchone()
            if row:
                doc_id = int(row["id"])
                con.execute(
                    "UPDATE documents SET title=COALESCE(?, title) WHERE id=?",
                    (title, doc_id),
                )
                return doc_id

            cur = con.execute(
                "INSERT INTO documents (source, doc_type, path, title) VALUES (?, ?, ?, ?)",
                (source, doc_type, path, title),
            )
            return int(cur.lastrowid)

    def clear_document_chunks(self, doc_id: int) -> None:
        with self._connect() as con:
            con.execute("DELETE FROM chunks WHERE doc_id=?", (doc_id,))

    def add_chunks(
        self,
        *,
        doc_id: int,
        texts: Iterable[str],
        tokens: Optional[Iterable[int]] = None,
        meta_jsons: Optional[Iterable[Optional[str]]] = None,
    ) -> None:
        token_list = list(tokens) if tokens is not None else None
        meta_list = list(meta_jsons) if meta_jsons is not None else None
        text_list = list(texts)

        if token_list is not None and len(token_list) != len(text_list):
            raise ValueError("tokens length must match texts length")
        if meta_list is not None and len(meta_list) != len(text_list):
            raise ValueError("meta_jsons length must match texts length")

        with self._connect() as con:
            for i, t in enumerate(text_list):
                tok = int(token_list[i]) if token_list is not None else _rough_token_count(t)
                meta = meta_list[i] if meta_list is not None else None
                con.execute(
                    "INSERT INTO chunks (doc_id, chunk_index, text, tokens, meta_json) VALUES (?, ?, ?, ?, ?)",
                    (doc_id, i, t, tok, meta),
                )

    def list_documents(self) -> list[dict[str, Any]]:
        with self._connect() as con:
            rows = con.execute(
                "SELECT id, source, doc_type, path, title, created_at FROM documents ORDER BY created_at DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def iter_chunks(self) -> Iterable[sqlite3.Row]:
        with self._connect() as con:
            rows = con.execute(
                """
                SELECT c.id, c.doc_id, c.chunk_index, c.text, c.tokens, c.meta_json,
                       d.source, d.doc_type, d.path, d.title
                FROM chunks c
                JOIN documents d ON d.id = c.doc_id
                """
            ).fetchall()
        for r in rows:
            yield r


def _rough_token_count(text: str) -> int:
    # Stima grossolana: 1 token ~ 4 caratteri (approssimazione OK per logging/budget)
    return max(1, len(text) // 4)