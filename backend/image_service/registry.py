"""Model Registry & Commercial License Policy Enforcer."""
from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional


class ModelRegistry:
    def __init__(self, licenses_path: Optional[str] = None) -> None:
        self.licenses_path = licenses_path or os.path.join(os.path.dirname(__file__), "licenses.json")
        with open(self.licenses_path, "r", encoding="utf-8") as f:
            self.data: Dict[str, Any] = json.load(f)
        self._validate_commercial_safety()

    def _validate_commercial_safety(self) -> None:
        prohibited = set(self.data.get("policy", {}).get("prohibited_licenses", []))
        for role, meta in self.data.get("models", {}).items():
            w_lic = meta.get("weights_license")
            c_lic = meta.get("code_license")
            if w_lic in prohibited or c_lic in prohibited or not meta.get("commercial_use_allowed", False):
                raise ValueError(f"Model '{meta.get('name')}' ({role}) violates commercial license policy")

    def get_role_model(self, role: str) -> Dict[str, Any]:
        models = self.data.get("models", {})
        if role not in models:
            raise KeyError(f"Unknown model role: {role}")
        return models[role]

    def list_roles(self) -> Dict[str, Dict[str, Any]]:
        return self.data.get("models", {})


_registry: Optional[ModelRegistry] = None


def get_model_registry() -> ModelRegistry:
    global _registry
    if _registry is None:
        _registry = ModelRegistry()
    return _registry
