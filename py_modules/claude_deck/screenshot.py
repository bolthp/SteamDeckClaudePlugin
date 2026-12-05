"""Grab the current game frame.

Strategy 1: capture one frame of gamescope's PipeWire stream with GStreamer.
Strategy 2: fall back to the newest screenshot Steam saved (Steam + R1).

Both paths need checking on a real Steam Deck in Game Mode; see README.
"""
import asyncio
import base64
import glob
import os
import shutil
import tempfile
import time
from dataclasses import dataclass
from typing import Optional

# Base64 image limit of the Messages API is 5 MB per image (of base64 text).
MAX_BASE64_BYTES = 5 * 1024 * 1024
CAPTURE_TIMEOUT_S = 8.0
STEAM_SCREENSHOT_MAX_AGE_S = 15 * 60


class ScreenshotError(Exception):
    pass


@dataclass
class Screenshot:
    media_type: str
    data_b64: str
    source: str  # "gamescope" | "steam"
    taken_at: float

    def as_image(self) -> tuple[str, str]:
        return self.media_type, self.data_b64


def _clean_env(user_home: str, uid: Optional[int]) -> dict[str, str]:
    """Env for system binaries.

    Decky's PyInstaller bundle sets LD_LIBRARY_PATH to its own libs, which breaks
    system tools; PipeWire also needs the user's runtime dir.
    """
    env = {k: v for k, v in os.environ.items() if k not in ("LD_LIBRARY_PATH", "LD_PRELOAD")}
    if uid is not None:
        env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{uid}")
    env["HOME"] = user_home
    return env


async def _capture_gamescope(user_home: str, uid: Optional[int]) -> Screenshot:
    gst = shutil.which("gst-launch-1.0")
    if not gst:
        raise ScreenshotError("gst-launch-1.0 not found")
    fd, path = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    try:
        proc = await asyncio.create_subprocess_exec(
            gst, "-q", "-e",
            "pipewiresrc", "do-timestamp=true", "num-buffers=1",
            "!", "videoconvert",
            "!", "pngenc", "snapshot=true",
            "!", "filesink", f"location={path}",
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
            env=_clean_env(user_home, uid),
        )
        try:
            _, stderr = await asyncio.wait_for(proc.communicate(), CAPTURE_TIMEOUT_S)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            raise ScreenshotError("gamescope capture timed out")
        if proc.returncode != 0 or os.path.getsize(path) == 0:
            raise ScreenshotError(f"gamescope capture failed: {stderr.decode(errors='replace')[-300:]}")
        with open(path, "rb") as f:
            return _encode(f.read(), "image/png", "gamescope", time.time())
    finally:
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass


def newest_steam_screenshot(user_home: str, appid: Optional[int]) -> Optional[str]:
    base = os.path.join(user_home, ".local", "share", "Steam", "userdata", "*", "760", "remote")
    app = str(appid) if appid else "*"
    candidates = glob.glob(os.path.join(base, app, "screenshots", "*.jpg"))
    candidates += glob.glob(os.path.join(base, app, "screenshots", "*.png"))
    return max(candidates, key=os.path.getmtime) if candidates else None


def _steam_screenshot(user_home: str, appid: Optional[int]) -> Screenshot:
    path = newest_steam_screenshot(user_home, appid)
    if not path:
        raise ScreenshotError("no Steam screenshots found")
    taken = os.path.getmtime(path)
    if time.time() - taken > STEAM_SCREENSHOT_MAX_AGE_S:
        raise ScreenshotError("newest Steam screenshot is older than 15 minutes")
    media_type = "image/png" if path.endswith(".png") else "image/jpeg"
    with open(path, "rb") as f:
        return _encode(f.read(), media_type, "steam", taken)


def _encode(raw: bytes, media_type: str, source: str, taken_at: float) -> Screenshot:
    data = base64.standard_b64encode(raw).decode("ascii")
    if len(data) > MAX_BASE64_BYTES:
        raise ScreenshotError("screenshot is larger than the 5 MB API limit")
    return Screenshot(media_type, data, source, taken_at)


async def capture(user_home: str, uid: Optional[int], appid: Optional[int], logger=None) -> Screenshot:
    errors = []
    try:
        return await _capture_gamescope(user_home, uid)
    except ScreenshotError as e:
        errors.append(str(e))
        if logger:
            logger.warning("Screenshot via gamescope failed: %s", e)
    try:
        return _steam_screenshot(user_home, appid)
    except ScreenshotError as e:
        errors.append(str(e))
    raise ScreenshotError("; ".join(errors))
