from typing import Any, Optional

BASE_SYSTEM = (
    "You are Claude, an assistant running inside a Steam Deck overlay. "
    "The user reads your answer on a small 7-inch screen while playing, so keep answers short "
    "and scannable: a few sentences or a short list. Answer in the language the user writes in. "
    "Avoid story spoilers beyond what the question needs; if a spoiler is required, warn first."
)

IMAGE_PLACEHOLDER = "[A screenshot of the game was attached to this message.]"


def build_system(game: Optional[dict[str, Any]], attach_game_context: bool) -> str:
    if attach_game_context and game and game.get("name"):
        return (
            f"{BASE_SYSTEM}\n\nThe user is currently playing \"{game['name']}\""
            f" (Steam app id {game.get('appid')}). Assume questions are about this game "
            "unless they say otherwise."
        )
    return BASE_SYSTEM


def build_messages(
    history: list[dict[str, Any]],
    image: Optional[tuple[str, str]] = None,
) -> list[dict[str, Any]]:
    """Turn stored history (whose last entry is the new user message) into API messages.

    `image` is (media_type, base64 data) and is attached only to the last user message;
    earlier screenshots are not stored and are replaced by a text placeholder.
    """
    messages: list[dict[str, Any]] = []
    for i, msg in enumerate(history):
        is_last = i == len(history) - 1
        text = msg["text"] or "(empty)"
        if msg["role"] == "user" and is_last and image is not None:
            media_type, data = image
            content: Any = [
                {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": data}},
                {"type": "text", "text": text},
            ]
        elif msg["role"] == "user" and msg.get("has_image"):
            content = f"{IMAGE_PLACEHOLDER}\n{text}"
        else:
            content = text
        # The API requires alternating roles; merge consecutive same-role turns
        # (e.g. a user message whose reply failed and was never stored).
        if messages and messages[-1]["role"] == msg["role"]:
            prev = messages[-1]
            prev["content"] = _as_blocks(prev["content"]) + _as_blocks(content)
        else:
            messages.append({"role": msg["role"], "content": content})
    # A conversation must start with a user turn.
    while messages and messages[0]["role"] != "user":
        messages.pop(0)
    return messages


def _as_blocks(content: Any) -> list[dict[str, Any]]:
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return list(content)
