import asyncio
import importlib
import os
import time

import pytest

from conftest import install_fake_decky
from claude_deck import screenshot
from claude_deck.claude_client import ChatResult


@pytest.fixture
def plugin_env(tmp_path, monkeypatch):
    decky = install_fake_decky(str(tmp_path / "settings"), str(tmp_path / "home"))
    import main

    importlib.reload(main)
    plugin = main.Plugin()
    return decky, main, plugin


async def run_and_wait(plugin, *args):
    rid = await plugin.send_message(*args)
    task = plugin.tasks.get(rid)
    if task:
        await task
    return rid


@pytest.mark.asyncio
async def test_send_message_persists_and_emits(plugin_env, monkeypatch):
    decky, main, plugin = plugin_env
    await plugin._main()
    captured = {}

    async def fake_stream(api_key, request, on_text):
        captured["request"] = request
        await on_text("The exit is on the left")
        return ChatResult(text="The exit is on the left", stop_reason="end_turn", usage={"output_tokens": 3})

    monkeypatch.setattr(main, "stream_chat", fake_stream)
    await plugin.save_settings({"api_key": "k"})
    game = {"appid": 620, "name": "Portal 2"}
    conv = await plugin.open_for_game(game)

    rid = await run_and_wait(plugin, conv["id"], "Where is the exit?", False, game)

    names = [e[0] for e in decky.events if e[1] == rid]
    assert names == ["claude_status", "claude_delta", "claude_done"]
    assert "Portal 2" in captured["request"]["system"]
    stored = (await plugin.get_conversation(conv["id"]))["messages"]
    assert [(m["role"], m["text"]) for m in stored] == [("user", "Where is the exit?"), ("assistant", "The exit is on the left")]
    # Reopening for the same game returns the same conversation.
    assert (await plugin.open_for_game(game))["id"] == conv["id"]


@pytest.mark.asyncio
async def test_refusal_is_reported_not_stored(plugin_env, monkeypatch):
    decky, main, plugin = plugin_env
    await plugin._main()

    async def fake_stream(api_key, request, on_text):
        return ChatResult(text="", stop_reason="refusal")

    monkeypatch.setattr(main, "stream_chat", fake_stream)
    conv = await plugin.new_conversation(None)
    rid = await run_and_wait(plugin, conv["id"], "q", False, None)
    err = [e for e in decky.events if e[0] == "claude_error" and e[1] == rid]
    assert err and err[0][2] == "refusal"
    roles = [m["role"] for m in (await plugin.get_conversation(conv["id"]))["messages"]]
    assert roles == ["user"]


@pytest.mark.asyncio
async def test_screenshot_failure_is_reported(plugin_env, monkeypatch):
    decky, main, plugin = plugin_env
    await plugin._main()

    async def failing_capture(*a, **k):
        raise screenshot.ScreenshotError("nope")

    monkeypatch.setattr(main.screenshot, "capture", failing_capture)
    conv = await plugin.new_conversation(None)
    rid = await run_and_wait(plugin, conv["id"], "q", True, None)
    err = [e for e in decky.events if e[0] == "claude_error" and e[1] == rid]
    assert err[0][2] == "screenshot"
    assert (await plugin.get_conversation(conv["id"]))["messages"] == []


@pytest.mark.asyncio
async def test_cancel(plugin_env, monkeypatch):
    decky, main, plugin = plugin_env
    await plugin._main()

    async def slow_stream(api_key, request, on_text):
        await asyncio.sleep(10)

    monkeypatch.setattr(main, "stream_chat", slow_stream)
    conv = await plugin.new_conversation(None)
    rid = await plugin.send_message(conv["id"], "q", False, None)
    await asyncio.sleep(0.05)
    task = plugin.tasks[rid]
    await plugin.cancel(rid)
    with pytest.raises(asyncio.CancelledError):
        await task
    assert ("claude_error", rid, "cancelled", "Stopped.") in decky.events


def test_steam_screenshot_fallback(tmp_path):
    shots = tmp_path / ".local/share/Steam/userdata/123/760/remote/620/screenshots"
    shots.mkdir(parents=True)
    old, new = shots / "old.jpg", shots / "new.jpg"
    old.write_bytes(b"old")
    new.write_bytes(b"new")
    os.utime(old, (time.time() - 100, time.time() - 100))
    assert screenshot.newest_steam_screenshot(str(tmp_path), 620) == str(new)
    raw, media_type, _ = screenshot._steam_screenshot(str(tmp_path), 620)
    assert raw == b"new" and media_type == "image/jpeg"
    os.utime(new, (time.time() - 3600, time.time() - 3600))
    os.utime(old, (time.time() - 3600, time.time() - 3600))
    with pytest.raises(screenshot.ScreenshotError):
        screenshot._steam_screenshot(str(tmp_path), 620)


@pytest.mark.asyncio
async def test_pairing_saves_key_and_emits(plugin_env, monkeypatch):
    from test_pairing import GOOD_KEY, http

    decky, main, plugin = plugin_env
    await plugin._main()

    async def ok(key, model):
        return None

    monkeypatch.setattr(main, "check_key", ok)
    monkeypatch.setattr(main, "lan_ip", lambda: "192.168.1.5")
    s = await plugin.start_pairing()
    assert s["url"].startswith("http://192.168.1.5:") and s["qr_url"].endswith(f"?code={s['code']}")
    port = int(s["url"].rsplit(":", 1)[1].rstrip("/"))
    status, _ = await http(port, "POST", "/submit", {"key": GOOD_KEY, "code": s["code"]})
    assert status == 200
    await asyncio.sleep(0.05)
    assert (await plugin.get_settings())["has_api_key"] is True
    done = [e for e in decky.events if e[0] == "pairing_done"]
    assert done[0][1] == "saved" and done[0][2]["has_api_key"] is True
    assert plugin.pairing is None


@pytest.mark.asyncio
async def test_pairing_needs_network(plugin_env, monkeypatch):
    decky, main, plugin = plugin_env
    await plugin._main()
    monkeypatch.setattr(main, "lan_ip", lambda: "127.0.0.1")
    assert "error" in await plugin.start_pairing()
    assert plugin.pairing is None


@pytest.mark.asyncio
async def test_demo_mode_replies_without_api(plugin_env, monkeypatch):
    decky, main, plugin = plugin_env
    await plugin._main()
    plugin.settings.update({"demo_mode": True})  # and no API key

    async def no_api(*args, **kwargs):
        raise AssertionError("demo mode must not call the API")

    async def fake_capture(*args):
        return screenshot.Screenshot("image/jpeg", "A" * 4096, "steam", time.time(), 1280, 720)

    monkeypatch.setattr(main, "stream_chat", no_api)
    monkeypatch.setattr(main.screenshot, "capture", fake_capture)
    monkeypatch.setattr("claude_deck.demo.CHUNK_DELAY_S", 0)
    conv = await plugin.new_conversation(None)
    rid = await run_and_wait(plugin, conv["id"], "Where is the key?", True, None)

    done = [e for e in decky.events if e[0] == "claude_done"]
    assert done and done[0][1] == rid
    reply = done[0][2]
    assert reply.startswith("Demo mode") and "Where is the key?" in reply and "1280×720 JPEG from steam" in reply
    deltas = "".join(e[2] for e in decky.events if e[0] == "claude_delta")
    assert deltas == reply
    stored = plugin.history.get(conv["id"])["messages"]
    assert [m["role"] for m in stored] == ["user", "assistant"] and stored[0]["has_image"]
