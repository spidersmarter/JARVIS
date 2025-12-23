from __future__ import annotations
from pathlib import Path
import re

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem, PageBreak
from reportlab.lib.enums import TA_CENTER

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
BULLET_RE = re.compile(r"^(\-|\*|\u2022)\s+(.*)$")
NUMBERED_RE = re.compile(r"^\d+[\.\)]\s+(.*)$")


def _styles():
    base = getSampleStyleSheet()
    # create a few custom styles (no explicit colors)
    base.add(ParagraphStyle(name="TitleCenter", parent=base["Title"], alignment=TA_CENTER))
    base.add(ParagraphStyle(name="H1", parent=base["Heading1"], spaceAfter=10))
    base.add(ParagraphStyle(name="H2", parent=base["Heading2"], spaceAfter=8))
    base.add(ParagraphStyle(name="H3", parent=base["Heading3"], spaceAfter=6))
    base.add(ParagraphStyle(name="Body", parent=base["BodyText"], leading=14, spaceAfter=6))
    return base


def markdown_to_pdf(md: str, out_path: Path, title: str | None = None) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=letter,
        leftMargin=1 * inch,
        rightMargin=1 * inch,
        topMargin=1 * inch,
        bottomMargin=1 * inch,
    )
    styles = _styles()
    story = []

    if title:
        story.append(Paragraph(title, styles["TitleCenter"]))
        story.append(Spacer(1, 0.25 * inch))

    lines = (md or "").splitlines()
    para_buf = []
    bullet_buf = []
    numbered_buf = []

    def flush_paragraph():
        nonlocal para_buf
        if para_buf:
            text = " ".join([x.strip() for x in para_buf]).strip()
            if text:
                # escape minimal
                text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                story.append(Paragraph(text, styles["Body"]))
            para_buf = []

    def flush_lists():
        nonlocal bullet_buf, numbered_buf

        if bullet_buf:
            items = [ListItem(Paragraph(t, styles["Body"])) for t in bullet_buf]
            story.append(ListFlowable(items, bulletType="bullet", leftIndent=18))
            story.append(Spacer(1, 0.1 * inch))
            bullet_buf = []

        if numbered_buf:
            items = [ListItem(Paragraph(t, styles["Body"])) for t in numbered_buf]
            story.append(ListFlowable(items, bulletType="1", leftIndent=18))
            story.append(Spacer(1, 0.1 * inch))
            numbered_buf = []

    for raw in lines:
        line = raw.rstrip()

        if line.strip() in {"---", "***", "___"}:
            flush_paragraph()
            flush_lists()
            story.append(Spacer(1, 0.15 * inch))
            continue

        if not line.strip():
            flush_paragraph()
            flush_lists()
            story.append(Spacer(1, 0.08 * inch))
            continue

        # headings
        m = HEADING_RE.match(line)
        if m:
            flush_paragraph()
            flush_lists()
            level = len(m.group(1))
            text = m.group(2).strip()
            text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

            if level <= 1:
                story.append(Paragraph(text, styles["H1"]))
            elif level == 2:
                story.append(Paragraph(text, styles["H2"]))
            else:
                story.append(Paragraph(text, styles["H3"]))
            continue

        # bullets
        m = BULLET_RE.match(line.strip())
        if m:
            flush_paragraph()
            flush_lists()  # keep list blocks separated cleanly
            bullet_buf.append(m.group(2).strip().replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
            continue

        # numbered
        m = NUMBERED_RE.match(line.strip())
        if m:
            flush_paragraph()
            flush_lists()
            numbered_buf.append(m.group(1).strip().replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
            continue

        para_buf.append(line)

    flush_paragraph()
    flush_lists()

    doc.build(story)
    return out_path