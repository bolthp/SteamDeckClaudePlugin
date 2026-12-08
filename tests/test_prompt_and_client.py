import json

import anthropic
import httpx2 as httpx
import pytest

from claude_deck.claude_client import ChatError, build_request, stream_chat
from claude_deck.prompt import IMAGE_PLACEHOLDER, build_messages, build_system


def msg(role, text, has_image=False):
    return {"role": role, "text": text, "has_image": has_image}


def test_system_prompt_game_context():
    game = {"appid": 620, "name": "Portal 2"}
    assert "Portal 2" in build_system(game, True)
    assert "Portal 2" not in build_system(game, False)
    assert "Portal" not in build_system(None, True)


def test_image_only_on_last_user_message():
    history = [msg("user", "first", has_image=True), msg("assistant", "ok"), msg("user", "now")]
    out = build_messages(history, ("image/png", "AAAA"))
    assert out[0]["content"].startswith(IMAGE_PLACEHOLDER)
    last = out[-1]["content"]
    assert last[0]["type"] == "image" and last[0]["source"]["data"] == "AAAA"
    assert last[1] == {"type": "text", "text": "now"}


def test_consecutive_user_messages_are_merged():
    # A failed reply leaves two user turns in a row; the API needs alternation.
    out = build_messages([msg("user", "a"), msg("user", "b")], ("image/png", "AAAA"))
    assert len(out) == 1
    types = [b["type"] for b in out[0]["content"]]
    assert types == ["text", "image", "text"]


def test_leading_assistant_turn_dropped():
    out = build_messages([msg("assistant", "hi"), msg("user", "q")])
    assert out == [{"role": "user", "content": "q"}]


def test_build_request_fallbacks_per_model():
    r = build_request("claude-opus-5-5", "low", "sys", [])
    assert r["fallbacks"] == "default" and r["betas"] == ["server-side-fallback-2026-07-01"]
    assert r["thinking"] == {"type": "adaptive"}
    assert r["output_config"] == {"effort": "low"}
    r = build_request("claude-haiku-5-5", "low", "sys", [])
    assert "fallbacks" not in r and "betas" not in r


def sse(events):
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()


def fake_stream(texts, stop_reason="end_turn"):
    events = [
        {"type": "message_start", "message": {
            "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
            "content": [], "stop_reason": None, "stop_sequence": None,
            "usage": {"input_tokens": 12, "output_tokens": 1}}},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
    ]
    events += [{"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": t}} for t in texts]
    events += [
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": stop_reason, "stop_sequence": None},
         "usage": {"output_tokens": 7}},
        {"type": "message_stop"},
    ]
    return sse(events)


def client_with(handler):
    return anthropic.AsyncAnthropic(
        api_key="test", max_retries=0, http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
    )


@pytest.mark.asyncio
async def test_stream_chat_streams_text_and_sends_request():
    seen = {}

    def handler(request: httpx.Request):
        seen["body"] = json.loads(request.content)
        seen["beta"] = request.headers.get("anthropic-beta")
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=fake_stream(["При", "вет"]))

    chunks = []

    async def on_text(t):
        chunks.append(t)

    req = build_request("claude-opus-5-5", "low", "sys", build_messages([msg("user", "hi")]))
    result = await stream_chat("test", req, on_text, client=client_with(handler))
    assert chunks == ["При", "вет"]
    assert result.text == "Привет"
    assert result.stop_reason == "end_turn"
    assert result.usage["output_tokens"] == 7
    assert seen["body"]["stream"] is True
    assert seen["body"]["fallbacks"] == "default"
    assert seen["body"]["model"] == "claude-opus-5-5"
    assert "server-side-fallback-2026-07-01" in seen["beta"]


@pytest.mark.asyncio
async def test_stream_chat_maps_auth_error():
    def handler(request):
        return httpx.Response(401, json={"type": "error", "error": {"type": "authentication_error", "message": "bad key"}})

    async def on_text(_):
        pass

    with pytest.raises(ChatError) as e:
        await stream_chat("x", build_request("claude-haiku-5-5", "low", "s", []), on_text, client=client_with(handler))
    assert e.value.code == "auth"


@pytest.mark.asyncio
async def test_stream_chat_requires_key():
    async def on_text(_):
        pass

    with pytest.raises(ChatError) as e:
        await stream_chat("", build_request("claude-haiku-5-5", "low", "s", []), on_text)
    assert e.value.code == "no_api_key"


@pytest.mark.asyncio
async def test_check_key():
    from claude_deck.claude_client import check_key

    def handler_for(status):
        def handler(request):
            assert request.url.path.endswith("/v1/models/claude-opus-5-5")
            if status == 200:
                return httpx.Response(200, json={"type": "model", "id": "claude-opus-5-5", "display_name": "x",
                                                 "created_at": "2026-01-01T00:00:00Z"})
            return httpx.Response(status, json={"type": "error", "error": {"type": "x", "message": "m"}})
        return handler

    assert await check_key("k", "claude-opus-5-5", client=client_with(handler_for(200))) is None
    assert "rejected" in await check_key("k", "claude-opus-5-5", client=client_with(handler_for(401)))
    assert "no access" in await check_key("k", "claude-opus-5-5", client=client_with(handler_for(403)))


@pytest.mark.asyncio
async def test_sdk_that_fails_to_load_is_reported(monkeypatch):
    """A Decky Python without matching native modules must give a readable error, not a dead plugin."""
    import sys

    from claude_deck.claude_client import check_key

    monkeypatch.setitem(sys.modules, "anthropic", None)  # makes `import anthropic` raise ImportError

    async def on_text(_):
        pass

    with pytest.raises(ChatError) as e:
        await stream_chat("k", build_request("claude-haiku-5-5", "low", "s", []), on_text)
    assert e.value.code == "sdk"
    assert "failed to load" in e.value.message
    assert "failed to load" in await check_key("k", "claude-opus-5-5")
