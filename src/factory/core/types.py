from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional


class RufusData(BaseModel):
    project_name: str = "Untitled Project"
    language: str = "English (US)"
    title: Optional[str] = None
    subtitle: Optional[str] = None
    description: Optional[str] = None
    usp: Optional[str] = None
    value_promise: Optional[str] = None
    toc_raw: Optional[str] = None
    sections: Dict[str, str] = Field(default_factory=dict)  # generic bucket


class ChapterSpec(BaseModel):
    chapter_id: str
    title: str
    objective: str
    must_include: List[str] = Field(default_factory=list)
    target_words: int = 1800


class ProjectSpec(BaseModel):
    run_id: str
    rufus: RufusData
    rules: List[str]
    chapters: List[ChapterSpec] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)