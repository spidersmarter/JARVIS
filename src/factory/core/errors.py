from __future__ import annotations


class JarvisError(Exception):
    """Base exception for all JARVIS-related errors."""


class ConfigError(JarvisError):
    """Raised when configuration files are missing or invalid."""


class RufusParseError(JarvisError):
    """Raised when RUFUS.md or RUFUS.docx cannot be parsed correctly."""


class TemplateError(JarvisError):
    """Raised when TEMPLATE.md is invalid or cannot be compiled."""


class LLMError(JarvisError):
    """Raised when an LLM call fails or returns unusable output."""


class QAError(JarvisError):
    """Raised when QA rules fail in a blocking way."""


class ExportError(JarvisError):
    """Raised when DOCX/PDF export fails."""