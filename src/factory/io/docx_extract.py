from __future__ import annotations

from pathlib import Path
from typing import Optional
from docx import Document

from factory.core.errors import RufusParseError


def extract_text_from_docx(docx_path: Path) -> str:
    """
    Extract readable text from a DOCX file.
    Includes paragraphs and table cell text.
    """
    if not docx_path.exists():
        raise RufusParseError(f"DOCX not found: {docx_path}")

    try:
        doc = Document(str(docx_path))
    except Exception as e:
        raise RufusParseError(f"Failed to open DOCX: {docx_path}. Error: {e}") from e

    parts: list[str] = []

    # Paragraphs
    for p in doc.paragraphs:
        text = (p.text or "").strip()
        if text:
            parts.append(text)

    # Tables
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                cell_text = (cell.text or "").strip()
                if cell_text:
                    parts.append(cell_text)

    # Join with newlines, then normalize a bit
    out = "\n".join(parts).strip()
    if not out:
        raise RufusParseError(f"DOCX contained no extractable text: {docx_path}")

    return out


def save_extracted_text(docx_path: Path, out_txt_path: Path) -> Path:
    """
    Extract text and write it to a .txt file (UTF-8).
    """
    text = extract_text_from_docx(docx_path)
    out_txt_path.parent.mkdir(parents=True, exist_ok=True)
    out_txt_path.write_text(text, encoding="utf-8")
    return out_txt_path


def ensure_rules_kb(
    project_root: Path,
    instructions_docx: Optional[Path] = None,
    plotty_manual_docx: Optional[Path] = None,
) -> dict[str, Path]:
    """
    Convenience helper: extract Instructions and PlottyBot manual into kb/rules/*.txt
    Returns a dict with produced paths.
    """
    rules_dir = project_root / "kb" / "rules"
    rules_dir.mkdir(parents=True, exist_ok=True)

    outputs: dict[str, Path] = {}

    if instructions_docx:
        out = rules_dir / "Instructions.txt"
        outputs["instructions"] = save_extracted_text(instructions_docx, out)

    if plotty_manual_docx:
        out = rules_dir / "PlottyBotManual.txt"
        outputs["plotty_manual"] = save_extracted_text(plotty_manual_docx, out)

    return outputs