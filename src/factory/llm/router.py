from __future__ import annotations

class ModelRouter:
    def __init__(self, models_cfg: dict):
        self.models_cfg = models_cfg

    def pick(self, task: str) -> dict:
        # task -> role -> model config
        routing = self.models_cfg.get("routing", {}).get("tasks", {})
        role = routing.get(task, "writer")
        return self.models_cfg["models"][role]