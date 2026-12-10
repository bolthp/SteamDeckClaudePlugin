import asyncio
import os
import pwd
import sys
import uuid
from typing import Any, Optional

import decky  # provided by Decky Loader at runtime

from claude_deck import screenshot
from claude_deck.claude_client import ChatError, build_request, check_key, stream_chat
from claude_deck.demo import stream_demo
from claude_deck.pairing import PairingServer, lan_ip
from claude_deck.history import HistoryStore
from claude_deck.prompt import build_messages, build_system
from claude_deck.settings import Settings


def _user_uid() -> Optional[int]:
    try:
        return pwd.getpwnam(decky.DECKY_USER).pw_uid
    except (KeyError, AttributeError):
        return None


def _game(game: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    if not game or not game.get("name"):
        return None
    try:
        appid = int(game.get("appid") or 0) or None
    except (TypeError, ValueError):
        appid = None
    return {"appid": appid, "name": str(game["name"])[:120]}


class Plugin:
    settings: Settings
    history: HistoryStore
    tasks: dict[str, asyncio.Task]

    async def _main(self):
        self.settings = Settings(decky.DECKY_PLUGIN_SETTINGS_DIR)
        self.history = HistoryStore(decky.DECKY_PLUGIN_SETTINGS_DIR)
        self.tasks = {}
        self.pairing = None
        decky.logger.info("Deck Assistant loaded (Python %s)", sys.version.split()[0])

    async def _unload(self):
        for task in self.tasks.values():
            task.cancel()
        if self.pairing:
            await self.pairing.stop("cancelled")
        decky.logger.info("Deck Assistant unloaded")

    async def _uninstall(self):
        pass

    # ---- settings -------------------------------------------------------

    async def get_settings(self) -> dict[str, Any]:
        return self.settings.public()

    async def save_settings(self, patch: dict[str, Any]) -> dict[str, Any]:
        return self.settings.update(patch or {})

    # ---- key entry from a phone -------------------------------------------

    async def start_pairing(self) -> dict[str, Any]:
        """Serve the key-entry page on the LAN. Ends with a `pairing_done` event."""
        if self.pairing:
            await self.pairing.stop("cancelled")

        async def validate(key: str):
            return await check_key(key, self.settings.get("model"))

        def save(key: str) -> None:
            self.settings.update({"api_key": key})

        async def on_done(reason: str) -> None:
            if self.pairing is server:
                self.pairing = None
            decky.logger.info("Key pairing finished: %s", reason)
            await decky.emit("pairing_done", reason, self.settings.public())

        ip = lan_ip()
        if ip.startswith("127."):
            return {"error": "Connect your Deck to Wi-Fi first."}
        server = PairingServer(validate, save, on_done)
        port = await server.start()
        self.pairing = server
        url = f"http://{ip}:{port}/"
        return {"url": url, "qr_url": f"{url}?code={server.code}", "code": server.code, "expires_at": server.expires_at}

    async def stop_pairing(self) -> None:
        if self.pairing:
            await self.pairing.stop("cancelled")

    # ---- history --------------------------------------------------------

    async def list_conversations(self) -> list[dict[str, Any]]:
        return self.history.list()

    async def get_conversation(self, conv_id: str) -> Optional[dict[str, Any]]:
        return self.history.get(conv_id)

    async def open_for_game(self, game: Optional[dict[str, Any]]) -> dict[str, Any]:
        """The latest conversation for the running game, or a new one."""
        game = _game(game)
        conv = self.history.latest_for_game(game["appid"] if game else None)
        return conv or self.history.create(game)

    async def new_conversation(self, game: Optional[dict[str, Any]]) -> dict[str, Any]:
        return self.history.create(_game(game))

    async def delete_conversation(self, conv_id: str) -> None:
        self.history.delete(conv_id)

    async def clear_history(self) -> None:
        self.history.clear()

    # ---- chat -----------------------------------------------------------

    async def send_message(
        self, conv_id: str, text: str, attach_screenshot: bool, game: Optional[dict[str, Any]]
    ) -> str:
        """Start a reply; progress arrives as claude_* events. Returns the request id."""
        if self.history.get(conv_id) is None:
            raise ValueError("unknown conversation")
        request_id = uuid.uuid4().hex
        task = asyncio.get_running_loop().create_task(
            self._run(request_id, conv_id, text, attach_screenshot, _game(game))
        )
        self.tasks[request_id] = task
        task.add_done_callback(lambda _: self.tasks.pop(request_id, None))
        return request_id

    async def cancel(self, request_id: str) -> None:
        task = self.tasks.get(request_id)
        if task:
            task.cancel()

    async def _run(
        self, request_id: str, conv_id: str, text: str, attach: bool, game: Optional[dict[str, Any]]
    ) -> None:
        try:
            shot = None
            if attach:
                await decky.emit("claude_status", request_id, "screenshot")
                try:
                    shot = await screenshot.capture(
                        decky.DECKY_USER_HOME, _user_uid(), game["appid"] if game else None, decky.logger
                    )
                except screenshot.ScreenshotError as e:
                    decky.logger.warning("Screenshot failed: %s", e)
                    raise ChatError(
                        "screenshot",
                        "Couldn't take a screenshot. Take one with Steam + R1 and try again.",
                    )

            self.history.append(conv_id, "user", text, has_image=shot is not None)
            conv = self.history.get(conv_id)
            request = build_request(
                self.settings.get("model"),
                self.settings.get("effort"),
                build_system(game or conv.get("game"), self.settings.get("attach_game_context")),
                build_messages(conv["messages"], shot.as_image() if shot else None),
            )
            await decky.emit("claude_status", request_id, "thinking")

            async def on_text(chunk: str) -> None:
                await decky.emit("claude_delta", request_id, chunk)

            if self.settings.get("demo_mode"):
                result = await stream_demo(text, shot, on_text)
            else:
                result = await stream_chat(self.settings.get("api_key"), request, on_text)

            if result.stop_reason == "refusal":
                raise ChatError("refusal", "Claude declined to answer this request.")
            reply = result.text
            if result.stop_reason == "max_tokens":
                reply += "\n\n[answer cut off]"
            self.history.append(conv_id, "assistant", reply)
            await decky.emit("claude_done", request_id, reply, result.usage)
        except asyncio.CancelledError:
            await decky.emit("claude_error", request_id, "cancelled", "Stopped.")
            raise
        except ChatError as e:
            await decky.emit("claude_error", request_id, e.code, e.message)
        except Exception as e:  # keep the UI from hanging on unexpected errors
            decky.logger.exception("Chat request failed")
            await decky.emit("claude_error", request_id, "internal", f"Internal error: {e}")

    async def test_screenshot(self, game: Optional[dict[str, Any]]) -> dict[str, Any]:
        """Diagnostics for the settings screen: which capture path works."""
        game = _game(game)
        try:
            shot = await screenshot.capture(
                decky.DECKY_USER_HOME, _user_uid(), game["appid"] if game else None, decky.logger
            )
            return {
                "ok": True,
                "source": shot.source,
                "bytes": len(shot.data_b64) * 3 // 4,
                "width": shot.width,
                "height": shot.height,
            }
        except screenshot.ScreenshotError as e:
            return {"ok": False, "error": str(e)}
