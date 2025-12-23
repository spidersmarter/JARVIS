from __future__ import annotations

from typing import Any, Dict, Optional
import httpx


class OllamaClient:
    """
    Minimal Ollama client with robust endpoint fallback:
    - tries /api/generate
    - if 404, falls back to /api/chat (message-based)
    """

    def __init__(self, base_url: str, timeout: float = 600.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def generate(
        self,
        *,
        model: str,
        prompt: str,
        system: Optional[str] = None,
        temperature: float = 0.7,
        top_p: float = 0.9,
        **kwargs: Any,
    ) -> str:
        # 1) Try /api/generate (classic)
        url_generate = f"{self.base_url}/api/generate"
        payload_generate: Dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "top_p": top_p,
            },
        }
        if system:
            payload_generate["system"] = system

        try:
            with httpx.Client(timeout=self.timeout) as client:
                r = client.post(url_generate, json=payload_generate)
                if r.status_code != 404:
                    r.raise_for_status()
                    data = r.json()
                    # Ollama /api/generate returns {"response": "...", ...}
                    return data.get("response", "").strip()
        except httpx.HTTPStatusError:
            # non-404 error -> re-raise after trying chat? no: better fallback only on 404
            raise

        # 2) Fallback /api/chat (newer / message-based)
        url_chat = f"{self.base_url}/api/chat"

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload_chat: Dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature,
                "top_p": top_p,
            },
        }

        with httpx.Client(timeout=self.timeout) as client:
            r = client.post(url_chat, json=payload_chat)
            r.raise_for_status()
            data = r.json()
            # Ollama /api/chat returns {"message": {"role":"assistant","content":"..."}, ...}
            msg = data.get("message") or {}
            return (msg.get("content") or "").strip()