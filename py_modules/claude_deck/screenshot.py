"""Grab the current game frame.

Strategy 1: capture one frame of gamescope's PipeWire stream with GStreamer.
Strategy 2: fall back to the newest screenshot Steam saved (Steam + R1).
Either way the image is sent as a JPEG no larger than MAX_EDGE on its long side:
a full-size PNG from a 4K display is over the API's 5 MB limit, and a smaller
image costs fewer tokens.

Both paths need checking on a real Steam Deck in Game Mode; see README.
"""
import asyncio
import base64
import glob
import os
import shutil
import struct
import tempfile
import time
from dataclasses import dataclass
from typing import Optional

# Base64 image limit of the Messages API is 5 MB per image (of base64 text).
MAX_BASE64_BYTES = 5 * 1024 * 1024
CAPTURE_TIMEOUT_S = 8.0
RESIZE_TIMEOUT_S = 8.0
# The Deck's own screen is 1280x800, so its frames are sent at full size.
MAX_EDGE = 1280
JPEG_QUALITY = 85
STEAM_SCREENSHOT_MAX_AGE_S = 15 * 60


class ScreenshotError(Exception):
    pass


@dataclass
class Screenshot:
    media_type: str
    data_b64: str
    source: str  # "gamescope" | "steam"
    taken_at: float
    width: Optional[int] = None
    height: Optional[int] = None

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


async def _gst(args: list[str], user_home: str, uid: Optional[int], timeout: float, what: str) -> None:
    gst = shutil.which("gst-launch-1.0")
    if not gst:
        raise ScreenshotError("gst-launch-1.0 not found")
    proc = await asyncio.create_subprocess_exec(
        gst, "-q", "-e", *args,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE,
        env=_clean_env(user_home, uid),
    )
    try:
        _, stderr = await asyncio.wait_for(proc.communicate(), timeout)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        raise ScreenshotError(f"{what} timed out")
    if proc.returncode != 0:
        raise ScreenshotError(f"{what} failed: {stderr.decode(errors='replace')[-300:]}")


def _temp_path(suffix: str) -> str:
    fd, path = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    return path


def _remove(*paths: str) -> None:
    for path in paths:
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass


def _read(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()


async def _capture_gamescope(user_home: str, uid: Optional[int]) -> tuple[bytes, str]:
    path = _temp_path(".jpg")
    try:
        await _gst(
            [
                "pipewiresrc", "do-timestamp=true", "num-buffers=1",
                "!", "videoconvert",
                "!", "jpegenc", f"quality={JPEG_QUALITY}", "snapshot=true",
                "!", "filesink", f"location={path}",
            ],
            user_home, uid, CAPTURE_TIMEOUT_S, "gamescope capture",
        )
        raw = _read(path)
    finally:
        _remove(path)
    if not raw:
        raise ScreenshotError("gamescope capture produced an empty image")
    return raw, "image/jpeg"


def image_size(raw: bytes) -> Optional[tuple[int, int]]:
    """Width and height of a PNG or JPEG, read from its header."""
    if raw[:8] == b"\x89PNG\r\n\x1a\n" and raw[12:16] == b"IHDR" and len(raw) >= 24:
        return struct.unpack(">II", raw[16:24])
    if raw[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 9 < len(raw):
        if raw[i] != 0xFF:
            return None
        marker = raw[i + 1]
        if marker == 0xFF:  # fill byte
            i += 1
            continue
        if marker in (0x01, 0xD8) or 0xD0 <= marker <= 0xD7:  # markers without a length
            i += 2
            continue
        (length,) = struct.unpack(">H", raw[i + 2:i + 4])
        # SOF0-SOF15 carry the frame size; C4 (DHT), C8 (JPG) and CC (DAC) don't.
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            height, width = struct.unpack(">HH", raw[i + 5:i + 9])
            return width, height
        i += 2 + length
    return None


def fit_size(width: int, height: int, max_edge: int = MAX_EDGE) -> tuple[int, int]:
    scale = min(1.0, max_edge / max(width, height))
    return max(1, round(width * scale)), max(1, round(height * scale))


async def _shrink(
    raw: bytes, media_type: str, user_home: str, uid: Optional[int], logger=None
) -> tuple[bytes, str, Optional[tuple[int, int]]]:
    """Scale an image down to MAX_EDGE and re-encode it as JPEG.

    Keeps the original if it is already a small JPEG, or if GStreamer can't convert it.
    """
    size = image_size(raw)
    if size is None:
        return raw, media_type, None
    target = fit_size(*size)
    if target == size and media_type == "image/jpeg":
        return raw, media_type, size
    src = _temp_path(".png" if media_type == "image/png" else ".jpg")
    dst = _temp_path(".jpg")
    try:
        with open(src, "wb") as f:
            f.write(raw)
        await _gst(
            [
                "filesrc", f"location={src}",
                "!", "decodebin",
                "!", "videoconvert",
                "!", "videoscale",
                "!", f"video/x-raw,width={target[0]},height={target[1]},pixel-aspect-ratio=1/1",
                "!", "jpegenc", f"quality={JPEG_QUALITY}", "snapshot=true",
                "!", "filesink", f"location={dst}",
            ],
            user_home, uid, RESIZE_TIMEOUT_S, "resize",
        )
        small = _read(dst)
    except ScreenshotError as e:
        if logger:
            logger.warning("Screenshot resize failed, sending it as is: %s", e)
        return raw, media_type, size
    finally:
        _remove(src, dst)
    if not small:
        return raw, media_type, size
    return small, "image/jpeg", target


def newest_steam_screenshot(user_home: str, appid: Optional[int]) -> Optional[str]:
    base = os.path.join(user_home, ".local", "share", "Steam", "userdata", "*", "760", "remote")
    app = str(appid) if appid else "*"
    candidates = glob.glob(os.path.join(base, app, "screenshots", "*.jpg"))
    candidates += glob.glob(os.path.join(base, app, "screenshots", "*.png"))
    return max(candidates, key=os.path.getmtime) if candidates else None


def _steam_screenshot(user_home: str, appid: Optional[int]) -> tuple[bytes, str, float]:
    path = newest_steam_screenshot(user_home, appid)
    if not path:
        raise ScreenshotError("no Steam screenshots found")
    taken = os.path.getmtime(path)
    if time.time() - taken > STEAM_SCREENSHOT_MAX_AGE_S:
        raise ScreenshotError("newest Steam screenshot is older than 15 minutes")
    media_type = "image/png" if path.endswith(".png") else "image/jpeg"
    with open(path, "rb") as f:
        return f.read(), media_type, taken


async def _finish(
    raw: bytes, media_type: str, source: str, taken_at: float, user_home: str, uid: Optional[int], logger
) -> Screenshot:
    raw, media_type, size = await _shrink(raw, media_type, user_home, uid, logger)
    data = base64.standard_b64encode(raw).decode("ascii")
    if len(data) > MAX_BASE64_BYTES:
        raise ScreenshotError("screenshot is larger than the 5 MB API limit")
    width, height = size if size else (None, None)
    return Screenshot(media_type, data, source, taken_at, width, height)


async def capture(user_home: str, uid: Optional[int], appid: Optional[int], logger=None) -> Screenshot:
    errors = []
    try:
        raw, media_type = await _capture_gamescope(user_home, uid)
        return await _finish(raw, media_type, "gamescope", time.time(), user_home, uid, logger)
    except ScreenshotError as e:
        errors.append(str(e))
        if logger:
            logger.warning("Screenshot via gamescope failed: %s", e)
    try:
        raw, media_type, taken = _steam_screenshot(user_home, appid)
        return await _finish(raw, media_type, "steam", taken, user_home, uid, logger)
    except ScreenshotError as e:
        errors.append(str(e))
    raise ScreenshotError("; ".join(errors))
