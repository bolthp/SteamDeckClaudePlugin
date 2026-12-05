"""Enter the API key from a phone: a one-shot web page served on the local network.

The Deck shows a QR code with http://<lan-ip>:<port>/?code=<6 digits>. The page posts the key
back; the code must match (constant-time compare, limited attempts) and the server shuts down
after success, a timeout, or too many wrong codes. Plain HTTP on the LAN: the short lifetime and
the one-time code are the protection, which is why it is meant for a home network.
"""
import asyncio
import hmac
import html
import secrets
import socket
import time
from typing import Awaitable, Callable, Optional
from urllib.parse import parse_qs, urlsplit

LIFETIME_S = 300
MAX_BAD_CODES = 5
MAX_REQUEST_BYTES = 8192

# validate(key) -> None if the key works, else an error message for the phone page.
Validator = Callable[[str], Awaitable[Optional[str]]]
OnDone = Callable[[str], Awaitable[None]]  # reason: "saved" | "timeout" | "locked" | "cancelled"


def lan_ip() -> str:
    """The address other devices on the network can reach (no packet is sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))  # TEST-NET address; connect() on UDP just picks a route
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def looks_like_key(key: str) -> bool:
    return key.startswith("sk-ant-") and 20 <= len(key) <= 300 and key.isascii() and " " not in key


PAGE = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Deck Assistant for Claude</title>
<style>
body{{font-family:system-ui,sans-serif;max-width:28rem;margin:2rem auto;padding:0 1rem;background:#1b1d22;color:#eee}}
input,button{{width:100%;box-sizing:border-box;font-size:1rem;padding:.7rem;margin:.4rem 0 1rem;border-radius:6px;border:1px solid #555;background:#2a2d34;color:#eee}}
button{{background:#d97757;border:0;font-weight:600;color:#111}}
.msg{{padding:.7rem;border-radius:6px;background:{msg_bg}}}
small{{opacity:.7}}
</style></head><body>
<h2>Deck Assistant for Claude</h2>
{body}
</body></html>"""

FORM = """{message}
<form method="post" action="/submit">
<label>Claude API key<input name="key" type="password" autocomplete="off" placeholder="sk-ant-..." required autofocus></label>
<label>Code shown on your Deck<input name="code" inputmode="numeric" pattern="[0-9]{{6}}" value="{code}" required></label>
<button type="submit">Send to Steam Deck</button>
</form>
<small>Create a key at platform.claude.com → API Keys. The key goes straight to your Deck over your local network.</small>"""


class PairingServer:
    def __init__(self, validate: Validator, save: Callable[[str], None], on_done: OnDone):
        self.validate = validate
        self.save = save
        self.on_done = on_done
        self.code = f"{secrets.randbelow(10**6):06d}"
        self.bad_codes = 0
        self.server: Optional[asyncio.base_events.Server] = None
        self.expires_at = 0.0
        self._timer: Optional[asyncio.Task] = None
        self._finished = False

    async def start(self, host: str = "0.0.0.0", port: int = 0) -> int:
        self.server = await asyncio.start_server(self._handle, host, port)
        self.expires_at = time.time() + LIFETIME_S
        self._timer = asyncio.get_running_loop().create_task(self._expire())
        return self.server.sockets[0].getsockname()[1]

    async def _expire(self) -> None:
        await asyncio.sleep(LIFETIME_S)
        await self.stop("timeout")

    async def stop(self, reason: str) -> None:
        if self._finished:
            return
        self._finished = True
        if self._timer and self._timer is not asyncio.current_task():
            self._timer.cancel()
        if self.server:
            self.server.close()
        await self.on_done(reason)

    # ---- HTTP ----------------------------------------------------------------

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            status, page, finish = await asyncio.wait_for(self._route(reader), timeout=20)
        except (asyncio.TimeoutError, ValueError, asyncio.IncompleteReadError, ConnectionError):
            status, page, finish = 400, self._page("Bad request.", ok=False), None
        body = page.encode()
        head = (
            f"HTTP/1.1 {status} {'OK' if status == 200 else 'Error'}\r\n"
            "Content-Type: text/html; charset=utf-8\r\n"
            f"Content-Length: {len(body)}\r\n"
            "Cache-Control: no-store\r\nConnection: close\r\n\r\n"
        )
        try:
            writer.write(head.encode() + body)
            await writer.drain()
        except ConnectionError:
            pass
        finally:
            writer.close()
        if finish:
            await self.stop(finish)

    async def _route(self, reader: asyncio.StreamReader):
        head = await reader.readuntil(b"\r\n\r\n")
        if len(head) > MAX_REQUEST_BYTES:
            raise ValueError("headers too large")
        lines = head.decode("latin-1").split("\r\n")
        method, target, _ = lines[0].split(" ", 2)
        headers = {}
        for line in lines[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                headers[k.strip().lower()] = v.strip()
        url = urlsplit(target)

        if method == "GET" and url.path == "/":
            code = parse_qs(url.query).get("code", [""])[0]
            code = code if code.isdigit() and len(code) == 6 else ""
            return 200, self._page(FORM.format(message="", code=code)), None

        if method == "POST" and url.path == "/submit":
            length = int(headers.get("content-length", "0"))
            if length > MAX_REQUEST_BYTES:
                raise ValueError("body too large")
            form = parse_qs((await reader.readexactly(length)).decode("utf-8", "replace"))
            key = form.get("key", [""])[0].strip()
            code = form.get("code", [""])[0].strip()
            return await self._submit(key, code)

        return 404, self._page("Not found.", ok=False), None

    async def _submit(self, key: str, code: str):
        if not hmac.compare_digest(code.encode(), self.code.encode()):
            self.bad_codes += 1
            if self.bad_codes >= MAX_BAD_CODES:
                return 403, self._page("Too many wrong codes. Start again on your Deck.", ok=False), "locked"
            return 403, self._form_with("Wrong code. Check the code on your Deck.", code=""), None
        if not looks_like_key(key):
            return 400, self._form_with("That doesn't look like a Claude API key (it starts with sk-ant-).", code), None
        error = await self.validate(key)
        if error:
            return 400, self._form_with(error, code), None
        self.save(key)
        return 200, self._page("✅ Key saved. You can close this page and go back to your Deck.", ok=True), "saved"

    def _form_with(self, message: str, code: str) -> str:
        msg = f'<p class="msg">{html.escape(message)}</p>'
        return self._page(FORM.format(message=msg, code=html.escape(code)), ok=False)

    @staticmethod
    def _page(body: str, ok: bool = True) -> str:
        if not body.lstrip().startswith(("<", "{")):
            body = f'<p class="msg">{html.escape(body)}</p>'
        return PAGE.format(body=body, msg_bg="#2d4a2d" if ok else "#5a2a2a")
