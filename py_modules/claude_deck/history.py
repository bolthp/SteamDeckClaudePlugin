import os
import time
import uuid
from typing import Any, Optional

from .jsonfile import read_json, write_json

MAX_MESSAGES_PER_CONVERSATION = 60
MAX_CONVERSATIONS = 50


class HistoryStore:
    """Conversations persisted as one JSON file.

    Images are never stored: a message only records `has_image`.
    """

    def __init__(self, settings_dir: str):
        self.path = os.path.join(settings_dir, "history.json")
        data = read_json(self.path, {})
        convs = data.get("conversations") if isinstance(data, dict) else None
        self.conversations: dict[str, dict[str, Any]] = convs if isinstance(convs, dict) else {}

    def _save(self) -> None:
        write_json(self.path, {"version": 1, "conversations": self.conversations})

    @staticmethod
    def _summary(conv: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": conv["id"],
            "title": conv["title"],
            "game": conv.get("game"),
            "updated": conv["updated"],
            "message_count": len(conv["messages"]),
        }

    def list(self) -> list[dict[str, Any]]:
        convs = sorted(self.conversations.values(), key=lambda c: c["updated"], reverse=True)
        return [self._summary(c) for c in convs]

    def get(self, conv_id: str) -> Optional[dict[str, Any]]:
        return self.conversations.get(conv_id)

    def latest_for_game(self, appid: Optional[int]) -> Optional[dict[str, Any]]:
        for summary in self.list():
            game = summary.get("game") or {}
            if game.get("appid") == appid:
                return self.conversations[summary["id"]]
        return None

    def create(self, game: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        now = time.time()
        conv = {
            "id": uuid.uuid4().hex,
            "title": "New chat",
            "game": game,
            "created": now,
            "updated": now,
            "messages": [],
        }
        self.conversations[conv["id"]] = conv
        self._prune()
        self._save()
        return conv

    def append(self, conv_id: str, role: str, text: str, has_image: bool = False) -> dict[str, Any]:
        conv = self.conversations[conv_id]
        msg = {"role": role, "text": text, "has_image": has_image, "ts": time.time()}
        conv["messages"].append(msg)
        if role == "user" and conv["title"] == "New chat" and text.strip():
            conv["title"] = text.strip().splitlines()[0][:60]
        del conv["messages"][:-MAX_MESSAGES_PER_CONVERSATION]
        conv["updated"] = msg["ts"]
        self._save()
        return msg

    def delete(self, conv_id: str) -> None:
        if self.conversations.pop(conv_id, None) is not None:
            self._save()

    def clear(self) -> None:
        self.conversations = {}
        self._save()

    def _prune(self) -> None:
        if len(self.conversations) <= MAX_CONVERSATIONS:
            return
        oldest = sorted(self.conversations.values(), key=lambda c: c["updated"])
        for conv in oldest[: len(self.conversations) - MAX_CONVERSATIONS]:
            del self.conversations[conv["id"]]
