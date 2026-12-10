import os
from typing import Any

from .jsonfile import read_json, write_json

MODELS = ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]
EFFORTS = ["low", "medium", "high"]

DEFAULTS: dict[str, Any] = {
    "api_key": "",
    "model": "claude-opus-5-5",
    "effort": "low",
    "attach_game_context": True,
    "demo_mode": False,
}


class Settings:
    def __init__(self, settings_dir: str):
        self.path = os.path.join(settings_dir, "settings.json")
        stored = read_json(self.path, {})
        self.data = {**DEFAULTS, **(stored if isinstance(stored, dict) else {})}

    def get(self, key: str) -> Any:
        return self.data.get(key, DEFAULTS.get(key))

    def public(self) -> dict[str, Any]:
        """Settings safe to send to the frontend: the key is masked."""
        key = self.data.get("api_key") or ""
        masked = f"{key[:7]}…{key[-4:]}" if len(key) > 12 else ("••••" if key else "")
        return {
            "has_api_key": bool(key),
            "api_key_masked": masked,
            "model": self.data["model"],
            "effort": self.data["effort"],
            "attach_game_context": bool(self.data["attach_game_context"]),
            "demo_mode": bool(self.data["demo_mode"]),
            "models": MODELS,
            "efforts": EFFORTS,
        }

    def update(self, patch: dict[str, Any]) -> dict[str, Any]:
        if "api_key" in patch:
            self.data["api_key"] = str(patch["api_key"] or "").strip()
        if patch.get("model") in MODELS:
            self.data["model"] = patch["model"]
        if patch.get("effort") in EFFORTS:
            self.data["effort"] = patch["effort"]
        if "attach_game_context" in patch:
            self.data["attach_game_context"] = bool(patch["attach_game_context"])
        if "demo_mode" in patch:
            self.data["demo_mode"] = bool(patch["demo_mode"])
        write_json(self.path, self.data)
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass
        return self.public()
