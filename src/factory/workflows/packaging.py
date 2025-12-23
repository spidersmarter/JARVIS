from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Optional

from factory.core.manifest import RunManifest


def _slugify(name: str, max_len: int = 80) -> str:
    s = name.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = re.sub(r"-{2,}", "-", s).strip("-")
    return s[:max_len] if len(s) > max_len else s


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def package_final_artifacts(
    *,
    title: str,
    run_id: str,
    final_dir: Path,
    docx_path: Optional[Path] = None,
    pdf_path: Optional[Path] = None,
    manifest: Optional[RunManifest] = None,
    manifest_path: Optional[Path] = None,
) -> dict[str, Path]:
    """
    Copia/rename in-place gli artifact finali con naming standard, genera checksum.
    Ritorna mappa {name: path} degli artifact finali.
    """
    final_dir.mkdir(parents=True, exist_ok=True)

    slug = _slugify(title) or "jarvis-book"
    version_tag = run_id  # puoi cambiare in v1, v2 ecc.

    outputs: dict[str, Path] = {}

    def _rename(src: Path, kind: str) -> Path:
        ext = src.suffix.lower()
        dst = final_dir / f"{slug}__{version_tag}__{kind}{ext}"
        if src.resolve() != dst.resolve():
            dst.write_bytes(src.read_bytes())
        return dst

    if docx_path and docx_path.exists():
        dst = _rename(docx_path, "manuscript")
        outputs["book_docx"] = dst

    if pdf_path and pdf_path.exists():
        dst = _rename(pdf_path, "manuscript")
        outputs["book_pdf"] = dst

    # Checksum file
    checksums_path = final_dir / f"{slug}__{version_tag}__checksums.sha256"
    lines: list[str] = []
    for k, p in outputs.items():
        lines.append(f"{sha256_file(p)}  {p.name}")
    checksums_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    outputs["checksums"] = checksums_path

    # Update manifest (se fornito)
    if manifest and manifest_path:
        for k, p in outputs.items():
            manifest.add_artifact(k, p)
        manifest.mark_step("packaging")
        manifest.save(manifest_path)

    return outputs