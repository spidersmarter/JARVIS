from __future__ import annotations
from pathlib import Path
import re
from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
BULLET_RE = re.compile(r"^(\-|\*|\u2022)\s+(.*)$")
NUMBERED_RE = re.compile(r"^\d+[\.\)]\s+(.*)$")


def _set_document_style(doc: Document) -> None:
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(11)

    # Margins (KDP-like neutral)
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)


def markdown_to_docx(md: str, out_path: Path, title: str | None = None) -> Path:
    doc = Document()
    _set_document_style(doc)

    if title:
        p = doc.add_paragraph()
        run = p.add_run(title)
        run.bold = True
        run.font.size = Pt(20)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        doc.add_paragraph("")  # spacer

    lines = (md or "").splitlines()
    buffer_paragraph = []

    def flush_paragraph():
        nonlocal buffer_paragraph
        if buffer_paragraph:
            text = " ".join([ln.strip() for ln in buffer_paragraph]).strip()
            if text:
                doc.add_paragraph(text)
            buffer_paragraph = []

    for raw in lines:
        line = raw.rstrip()

        # separators / horizontal rules
        if line.strip() in {"---", "***", "___"}:
            flush_paragraph()
            doc.add_paragraph("")
            continue

        # blank line => paragraph break
        if not line.strip():
            flush_paragraph()
            continue

        # heading
        m = HEADING_RE.match(line)
        if m:
            flush_paragraph()
            level = len(m.group(1))
            text = m.group(2).strip()

            # Map md heading -> docx heading styles
            # docx supports Heading 1..9
            doc.add_paragraph(text, style=f"Heading {min(level, 4)}")
            continue

        # bullet
        m = BULLET_RE.match(line.strip())
        if m:
            flush_paragraph()
            text = m.group(2).strip()
            doc.add_paragraph(text, style="List Bullet")
            continue

        # numbered
        m = NUMBERED_RE.match(line.strip())
        if m:
            flush_paragraph()
            text = m.group(1).strip()
            doc.add_paragraph(text, style="List Number")
            continue

        # normal text -> buffer
        buffer_paragraph.append(line)

    flush_paragraph()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    return out_path