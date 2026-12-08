from __future__ import annotations

import sys
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Optional

if TYPE_CHECKING:
    import anthropic

MAX_TOKENS = 16000
FALLBACK_BETA = "server-side-fallback-2026-07-01"
# Models that accept server-side refusal fallbacks with `fallbacks: "default"`.
FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5"}


@dataclass
class ChatResult:
    text: str
    stop_reason: Optional[str]
    usage: dict[str, Any] = field(default_factory=dict)


class ChatError(Exception):
    """An error with a short message meant for the user."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _sdk():
    """Import the SDK lazily, so settings and history keep working if it fails to load
    (for example, a Decky Loader whose Python has no matching native modules)."""
    try:
        import anthropic

        return anthropic
    except Exception as e:
        py = ".".join(map(str, sys.version_info[:2]))
        raise ChatError("sdk", f"Claude SDK failed to load on Python {py}: {e}") from e


def build_request(model: str, effort: str, system: str, messages: list[dict[str, Any]]) -> dict[str, Any]:
    req: dict[str, Any] = {
        "model": model,
        "max_tokens": MAX_TOKENS,
        "system": system,
        "messages": messages,
        "thinking": {"type": "adaptive"},
        "output_config": {"effort": effort},
    }
    if model in FALLBACK_MODELS:
        req["betas"] = [FALLBACK_BETA]
        req["fallbacks"] = "default"
    return req


async def stream_chat(
    api_key: str,
    request: dict[str, Any],
    on_text: Callable[[str], Awaitable[None]],
    client: Optional[anthropic.AsyncAnthropic] = None,
) -> ChatResult:
    if not api_key and client is None:
        raise ChatError("no_api_key", "Add your Claude API key in the plugin settings.")
    anthropic = _sdk()
    client = client or anthropic.AsyncAnthropic(api_key=api_key)
    try:
        async with client.beta.messages.stream(**request) as stream:
            async for text in stream.text_stream:
                await on_text(text)
            final = await stream.get_final_message()
    except anthropic.AuthenticationError:
        raise ChatError("auth", "The API key was rejected. Check it in the settings.")
    except anthropic.PermissionDeniedError:
        raise ChatError("permission", "This API key has no access to the selected model.")
    except anthropic.RateLimitError:
        raise ChatError("rate_limit", "Rate limit reached. Try again in a minute.")
    except anthropic.BadRequestError as e:
        raise ChatError("bad_request", f"Request rejected: {_api_message(e)}")
    except anthropic.APIStatusError as e:
        raise ChatError("api", f"API error ({e.status_code}): {_api_message(e)}")
    except anthropic.APIConnectionError:
        raise ChatError("network", "Can't reach the API. Check your internet connection.")

    text = "".join(b.text for b in final.content if getattr(b, "type", None) == "text")
    usage = {
        "input_tokens": final.usage.input_tokens,
        "output_tokens": final.usage.output_tokens,
    }
    return ChatResult(text=text, stop_reason=final.stop_reason, usage=usage)


async def check_key(
    api_key: str, model: str, client: Optional[anthropic.AsyncAnthropic] = None
) -> Optional[str]:
    """Check a key with a free Models API call. Returns an error message, or None if it works."""
    try:
        anthropic = _sdk()
    except ChatError as e:
        return e.message
    client = client or anthropic.AsyncAnthropic(api_key=api_key, max_retries=1, timeout=15)
    try:
        await client.models.retrieve(model)
    except anthropic.AuthenticationError:
        return "The API key was rejected. Check that you copied all of it."
    except anthropic.PermissionDeniedError:
        return "This key works, but has no access to the selected model."
    except anthropic.NotFoundError:
        return None  # key is valid; the model id is the plugin's problem, not the key's
    except anthropic.APIStatusError as e:
        return f"Couldn't check the key: API error {e.status_code}."
    except anthropic.APIConnectionError:
        return "Your Deck can't reach the Claude API. Check its Wi-Fi."
    return None


def _api_message(e: anthropic.APIStatusError) -> str:
    body = e.body if isinstance(e.body, dict) else {}
    err = body.get("error") if isinstance(body.get("error"), dict) else {}
    return str(err.get("message") or e.message)[:200]
