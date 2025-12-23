from __future__ import annotations
from factory.core.types import ChapterSpec, RufusData
import re


def derive_chapters(rufus: RufusData, default_target_words: int) -> list[ChapterSpec]:
    """
    Minimal: se c'è toc_raw, prova a estrarre "Chapter X" o "Capitolo X".
    Altrimenti crea 10 capitoli generici (placeholder).
    """
    chapters: list[ChapterSpec] = []
    toc = rufus.toc_raw or ""
    lines = [ln.strip("-• \t") for ln in toc.splitlines() if ln.strip()]
    chap_re = re.compile(r"^(Chapter|Capitolo)\s+(\d+)\s*[:–-]\s*(.+)$", re.I)

    for ln in lines:
        m = chap_re.match(ln)
        if m:
            n = m.group(2)
            title = m.group(3).strip()
            chapters.append(ChapterSpec(
                chapter_id=f"ch_{int(n):02d}",
                title=title,
                objective=f"Teach and train: {title}",
                target_words=default_target_words,
            ))

    if not chapters:
        for i in range(1, 11):
            chapters.append(ChapterSpec(
                chapter_id=f"ch_{i:02d}",
                title=f"Chapter {i}",
                objective="Draft content from RUFUS pillars.",
                target_words=default_target_words,
            ))
    return chapters