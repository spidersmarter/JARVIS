from __future__ import annotations

from pathlib import Path
from typing import Optional

from factory.render.md_lint import lint_markdown
from factory.render.docx_writer import markdown_to_docx
from factory.render.pdf_writer import markdown_to_pdf
from factory.workflows.packaging import package_final_artifacts


def export_artifacts(
    *,
    book_md_path: Path,
    out_dir: Path,
    title: str,
    build_docx: bool = True,
    build_pdf: bool = True,
    run_id: Optional[str] = None,
) -> dict[str, Path]:
    """
    Exports:
    - linted markdown copy
    - docx
    - pdf
    - packaged outputs with stable naming + checksums
    """
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1) Lint markdown (deterministico)
    raw = book_md_path.read_text(encoding="utf-8")
    clean = lint_markdown(raw)

    linted_md = out_dir / "book.linted.md"
    linted_md.write_text(clean, encoding="utf-8")

    docx_path: Optional[Path] = None
    pdf_path: Optional[Path] = None

    # 2) DOCX
    if build_docx:
        docx_path = out_dir / "book.docx"
        markdown_to_docx(md=clean, out_path=docx_path, title=title)

    # 3) PDF
    if build_pdf:
        pdf_path = out_dir / "book.pdf"
        markdown_to_pdf(md=clean, out_path=pdf_path, title=title)

    # 4) Packaging (rename + checksum)
    packaged = package_final_artifacts(
        title=title,
        run_id=run_id or "run",
        final_dir=out_dir,
        docx_path=docx_path,
        pdf_path=pdf_path,
        manifest=None,
        manifest_path=None,
    )

    packaged["book_linted_md"] = linted_md
    return packaged