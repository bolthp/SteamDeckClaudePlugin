"""Demo mode: a canned reply streamed like a real one, with no API call.

For testing the chat UI (streaming, Stop, history, screenshots) without an API key.
"""
import asyncio
from typing import Awaitable, Callable, Optional

from .claude_client import ChatResult
from .screenshot import Screenshot

CHUNK_DELAY_S = 0.04


def demo_text(prompt: str, shot: Optional[Screenshot]) -> str:
    asked = prompt if len(prompt) <= 80 else prompt[:79] + "…"
    if shot:
        size = f"{shot.width}×{shot.height} " if shot.width and shot.height else ""
        kb = round(len(shot.data_b64) * 3 / 4 / 1024)
        image = f"Screenshot: {size}{shot.media_type.split('/')[-1].upper()} from {shot.source}, {kb} KB."
    else:
        image = "No screenshot attached."
    return (
        "Demo mode: this reply is canned. Nothing was sent to Claude.\n\n"
        f"You asked: “{asked}”\n{image}\n\n"
        "This paragraph is here so the reply is long enough to test scrolling "
        "with the D-pad and the Stop button while it streams. A real answer would "
        "look at your question and screenshot and suggest what to do next.\n\n"
        "Turn off Demo mode in the settings to talk to Claude."
    )


async def stream_demo(
    prompt: str, shot: Optional[Screenshot], on_text: Callable[[str], Awaitable[None]]
) -> ChatResult:
    text = demo_text(prompt, shot)
    words = text.split(" ")
    for i, word in enumerate(words):
        await asyncio.sleep(CHUNK_DELAY_S)
        await on_text(word if i == len(words) - 1 else word + " ")
    return ChatResult(text=text, stop_reason="end_turn", usage={"input_tokens": 0, "output_tokens": 0})
