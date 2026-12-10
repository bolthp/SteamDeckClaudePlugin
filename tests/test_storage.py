import json
import os

from claude_deck import history as history_mod
from claude_deck.history import HistoryStore
from claude_deck.settings import Settings


def test_settings_defaults_and_masking(tmp_path):
    s = Settings(str(tmp_path))
    pub = s.public()
    assert pub["has_api_key"] is False
    assert pub["model"] == "claude-opus-5-5"
    assert pub["demo_mode"] is False
    assert s.update({"demo_mode": True})["demo_mode"] is True

    pub = s.update({"api_key": "  sk-ant-api03-abcdefghijklmnop  ", "model": "claude-haiku-5-5"})
    assert pub["has_api_key"] is True
    assert "abcdefghijk" not in pub["api_key_masked"]
    assert "api_key" not in pub
    assert s.get("api_key") == "sk-ant-api03-abcdefghijklmnop"

    # Persisted, private file, and invalid values are ignored.
    s2 = Settings(str(tmp_path))
    assert s2.get("model") == "claude-haiku-5-5"
    s2.update({"model": "gpt-whatever", "effort": "extreme"})
    assert s2.get("model") == "claude-haiku-5-5"
    assert s2.get("effort") == "low"
    assert oct(os.stat(s2.path).st_mode & 0o777) == "0o600"


def test_settings_survive_corrupt_file(tmp_path):
    (tmp_path / "settings.json").write_text("{not json")
    assert Settings(str(tmp_path)).get("model") == "claude-opus-5-5"


def test_history_roundtrip_and_titles(tmp_path):
    h = HistoryStore(str(tmp_path))
    game = {"appid": 620, "name": "Portal 2"}
    conv = h.create(game)
    h.append(conv["id"], "user", "How do I beat chapter 3?\nin detail", has_image=True)
    h.append(conv["id"], "assistant", "Use a portal on the wall.")

    h2 = HistoryStore(str(tmp_path))
    loaded = h2.get(conv["id"])
    assert loaded["title"] == "How do I beat chapter 3?"
    assert [m["role"] for m in loaded["messages"]] == ["user", "assistant"]
    assert loaded["messages"][0]["has_image"] is True
    assert h2.latest_for_game(620)["id"] == conv["id"]
    assert h2.latest_for_game(999) is None
    # No image data is ever written to disk.
    assert "base64" not in (tmp_path / "history.json").read_text()


def test_history_limits(tmp_path, monkeypatch):
    monkeypatch.setattr(history_mod, "MAX_MESSAGES_PER_CONVERSATION", 4)
    monkeypatch.setattr(history_mod, "MAX_CONVERSATIONS", 2)
    h = HistoryStore(str(tmp_path))
    c = h.create(None)
    for i in range(10):
        h.append(c["id"], "user" if i % 2 == 0 else "assistant", f"m{i}")
    assert [m["text"] for m in h.get(c["id"])["messages"]] == ["m6", "m7", "m8", "m9"]
    h.create(None)
    h.create(None)
    assert len(h.list()) == 2


def test_history_delete_and_clear(tmp_path):
    h = HistoryStore(str(tmp_path))
    a, b = h.create(None), h.create(None)
    h.delete(a["id"])
    assert [c["id"] for c in h.list()] == [b["id"]]
    h.clear()
    assert h.list() == []
    assert json.loads((tmp_path / "history.json").read_text())["conversations"] == {}
