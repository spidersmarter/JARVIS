from __future__ import annotations

import re


def normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def strip_trailing_spaces(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.split("\n"))


def collapse_blank_lines(text: str, max_blank: int = 2) -> str:
    # Permette al massimo `max_blank` righe vuote consecutive
    pattern = r"\n" + (r"\n" * max_blank) + r"+"
    return re.sub(pattern, "\n" * (max_blank + 1), text)


def ensure_heading_spacing(text: str) -> str:
    """
    Garantisce una riga vuota prima di un heading, se serve.
    """
    lines = text.split("\n")
    out: list[str] = []
    for i, line in enumerate(lines):
        if line.startswith("#"):
            # se la riga precedente non è vuota, inserisci vuota
            if out and out[-1].strip() != "":
                out.append("")
        out.append(line)
    return "\n".join(out)


def normalize_hr(text: str) -> str:
    # Normalizza separatori markdown a "---"
    return re.sub(r"^\s*([-*_])\1\1+\s*$", "---", text, flags=re.MULTILINE)


def lint_markdown(text: str) -> str:
    """
    Lint minimale e sicuro (non cambia contenuto semantico).
    """
    text = normalize_newlines(text)
    text = strip_trailing_spaces(text)
    text = normalize_hr(text)
    text = ensure_heading_spacing(text)
    text = collapse_blank_lines(text, max_blank=2)
    return text.strip() + "\n"