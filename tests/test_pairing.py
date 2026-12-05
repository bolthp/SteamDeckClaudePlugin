import asyncio
from urllib.parse import urlencode

import pytest

from claude_deck import pairing
from claude_deck.pairing import PairingServer, looks_like_key

GOOD_KEY = "sk-ant-api03-" + "a" * 40


async def http(port, method, path, form=None):
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    body = urlencode(form).encode() if form is not None else b""
    req = f"{method} {path} HTTP/1.1\r\nHost: deck\r\nContent-Length: {len(body)}\r\n"
    if form is not None:
        req += "Content-Type: application/x-www-form-urlencoded\r\n"
    writer.write(req.encode() + b"\r\n" + body)
    await writer.drain()
    raw = await reader.read()
    writer.close()
    head, _, page = raw.decode().partition("\r\n\r\n")
    return int(head.split(" ")[1]), page


class Harness:
    def __init__(self, validate_result=None):
        self.saved = []
        self.done = []
        self.validated = []

        async def validate(key):
            self.validated.append(key)
            return validate_result

        async def on_done(reason):
            self.done.append(reason)

        self.server = PairingServer(validate, self.saved.append, on_done)

    async def start(self):
        return await self.server.start("127.0.0.1", 0)


def test_looks_like_key():
    assert looks_like_key(GOOD_KEY)
    assert not looks_like_key("sk-ant-short")
    assert not looks_like_key("hello world " * 5)
    assert not looks_like_key("sk-ant-" + "ы" * 30)


@pytest.mark.asyncio
async def test_form_prefills_code_from_qr_link():
    h = Harness()
    port = await h.start()
    status, page = await http(port, "GET", f"/?code={h.server.code}")
    assert status == 200 and f'value="{h.server.code}"' in page
    status, page = await http(port, "GET", "/?code=<script>")
    assert status == 200 and "<script>" not in page
    assert (await http(port, "GET", "/other"))[0] == 404
    await h.server.stop("cancelled")


@pytest.mark.asyncio
async def test_successful_submit_saves_and_stops():
    h = Harness()
    port = await h.start()
    status, page = await http(port, "POST", "/submit", {"key": f"  {GOOD_KEY} ", "code": h.server.code})
    assert status == 200 and "Key saved" in page
    await asyncio.sleep(0.05)
    assert h.saved == [GOOD_KEY]
    assert h.done == ["saved"]
    with pytest.raises(OSError):
        await http(port, "GET", "/")


@pytest.mark.asyncio
async def test_wrong_code_and_lockout():
    h = Harness()
    port = await h.start()
    wrong = "000000" if h.server.code != "000000" else "111111"
    for _ in range(pairing.MAX_BAD_CODES - 1):
        status, page = await http(port, "POST", "/submit", {"key": GOOD_KEY, "code": wrong})
        assert status == 403 and "Wrong code" in page
    status, page = await http(port, "POST", "/submit", {"key": GOOD_KEY, "code": wrong})
    assert "Too many wrong codes" in page
    await asyncio.sleep(0.05)
    assert h.saved == [] and h.validated == [] and h.done == ["locked"]


@pytest.mark.asyncio
async def test_invalid_key_keeps_server_running():
    h = Harness(validate_result="The API key was rejected.")
    port = await h.start()
    status, page = await http(port, "POST", "/submit", {"key": "not-a-key", "code": h.server.code})
    assert status == 400 and "sk-ant-" in page and h.validated == []
    status, page = await http(port, "POST", "/submit", {"key": GOOD_KEY, "code": h.server.code})
    assert status == 400 and "rejected" in page
    assert h.saved == [] and h.done == []
    await h.server.stop("cancelled")
    assert h.done == ["cancelled"]


@pytest.mark.asyncio
async def test_timeout(monkeypatch):
    monkeypatch.setattr(pairing, "LIFETIME_S", 0.05)
    h = Harness()
    await h.start()
    await asyncio.sleep(0.2)
    assert h.done == ["timeout"]


@pytest.mark.asyncio
async def test_garbage_request_is_rejected():
    h = Harness()
    port = await h.start()
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    writer.write(b"POST /submit HTTP/1.1\r\nContent-Length: 999999\r\n\r\n")
    await writer.drain()
    raw = await reader.read()
    assert raw.startswith(b"HTTP/1.1 400")
    await h.server.stop("cancelled")
