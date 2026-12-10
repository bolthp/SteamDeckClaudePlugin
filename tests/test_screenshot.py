import os
import shutil
import struct
import subprocess
import time

import pytest

from claude_deck import screenshot


def png_header(width: int, height: int) -> bytes:
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", width, height) + b"\x08\x02\x00\x00\x00"


def jpeg_header(width: int, height: int) -> bytes:
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00" + b"\x00" * 9
    sof0 = b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, height, width, 1) + b"\x01\x11\x00"
    return b"\xff\xd8" + app0 + sof0 + b"\xff\xd9"


def test_image_size():
    assert screenshot.image_size(png_header(3840, 2160)) == (3840, 2160)
    assert screenshot.image_size(jpeg_header(1280, 800)) == (1280, 800)
    assert screenshot.image_size(b"not an image") is None


def test_fit_size():
    assert screenshot.fit_size(3840, 2160) == (1280, 720)
    assert screenshot.fit_size(1080, 1920) == (720, 1280)
    assert screenshot.fit_size(1280, 800) == (1280, 800)
    assert screenshot.fit_size(640, 400) == (640, 400)


@pytest.mark.asyncio
async def test_small_jpeg_is_sent_as_is(monkeypatch):
    async def no_gst(*args, **kwargs):
        raise AssertionError("GStreamer should not run")

    monkeypatch.setattr(screenshot, "_gst", no_gst)
    raw = jpeg_header(1280, 800)
    assert await screenshot._shrink(raw, "image/jpeg", "/tmp", None) == (raw, "image/jpeg", (1280, 800))


@pytest.mark.asyncio
async def test_failed_resize_keeps_original(monkeypatch):
    async def failing_gst(*args, **kwargs):
        raise screenshot.ScreenshotError("resize failed: no jpegenc")

    monkeypatch.setattr(screenshot, "_gst", failing_gst)
    raw = png_header(3840, 2160)
    assert await screenshot._shrink(raw, "image/png", "/tmp", None) == (raw, "image/png", (3840, 2160))


@pytest.mark.asyncio
async def test_steam_png_is_shrunk_to_jpeg(tmp_path, monkeypatch):
    async def fake_gst(args, *rest):
        assert "video/x-raw,width=1280,height=720,pixel-aspect-ratio=1/1" in args
        dst = args[args.index("filesink") + 1].split("=", 1)[1]
        with open(dst, "wb") as f:
            f.write(jpeg_header(1280, 720))

    async def no_gamescope(*args):
        raise screenshot.ScreenshotError("no pipewire")

    monkeypatch.setattr(screenshot, "_gst", fake_gst)
    monkeypatch.setattr(screenshot, "_capture_gamescope", no_gamescope)
    shots = tmp_path / ".local/share/Steam/userdata/1/760/remote/620/screenshots"
    shots.mkdir(parents=True)
    (shots / "a.png").write_bytes(png_header(3840, 2160))
    shot = await screenshot.capture(str(tmp_path), None, 620)
    assert (shot.source, shot.media_type, shot.width, shot.height) == ("steam", "image/jpeg", 1280, 720)


@pytest.mark.skipif(not shutil.which("gst-launch-1.0"), reason="GStreamer not installed")
@pytest.mark.asyncio
async def test_real_gstreamer_resize(tmp_path, monkeypatch):
    # Keep LD_LIBRARY_PATH here: a GStreamer unpacked outside the system needs it.
    monkeypatch.setattr(screenshot, "_clean_env", lambda home, uid: dict(os.environ))
    src = tmp_path / "big.png"
    subprocess.run(
        ["gst-launch-1.0", "-q", "-e", "videotestsrc", "num-buffers=1",
         "!", "video/x-raw,width=3840,height=2160", "!", "videoconvert",
         "!", "pngenc", "snapshot=true", "!", "filesink", f"location={src}"],
        check=True,
    )
    raw, media_type, size = await screenshot._shrink(src.read_bytes(), "image/png", str(tmp_path), None)
    assert media_type == "image/jpeg" and size == (1280, 720)
    assert screenshot.image_size(raw) == (1280, 720)
    assert len(raw) < 1_000_000
