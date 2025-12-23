from __future__ import annotations
from pathlib import Path
import re
from factory.core.types import RufusData


SECTION_RE = re.compile(r"^#+\s*(.+?)\s*$", re.M)


def parse_rufus_markdown(text: str) -> RufusData:
    # Estrae sezioni per heading (# / ## / ###)
    headings = list(SECTION_RE.finditer(text))
    sections = {}
    if not headings:
        return RufusData(sections={"RAW": text})

    for i, m in enumerate(headings):
        title = m.group(1).strip()
        start = m.end()
        end = headings[i + 1].start() if i + 1 < len(headings) else len(text)
        body = text[start:end].strip()
        sections[title] = body

    # euristiche comuni
    def find_any(keys):
        for k in keys:
            for sec_name, sec_body in sections.items():
                if k.lower() in sec_name.lower():
                    return sec_body
        return None

    r = RufusData(sections=sections)
    r.toc_raw = find_any(["TOC", "Indice", "Outline"])
    r.usp = find_any(["USP", "Unique", "Differentiator"])
    r.value_promise = find_any(["Value Promise", "Promise", "Proposta di valore"])
    return r


def load_rufus(path: Path) -> RufusData:
    text = path.read_text(encoding="utf-8")
    return parse_rufus_markdown(text)