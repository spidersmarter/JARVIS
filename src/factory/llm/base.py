from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Dict, Any


@dataclass(frozen=True)
class LLMRequest:
    model: str
    prompt: str
    system: Optional[str] = None
    temperature: float = 0.6
    top_p: float = 0.9
    num_ctx: int = 8192
    extra: Dict[str, Any] | None = None


class LLMClient(ABC):
    @abstractmethod
    def generate(self, req: LLMRequest) -> str:
        """
        Return the model response as plain text.
        Must raise LLMError on failure.
        """
        raise NotImplementedError