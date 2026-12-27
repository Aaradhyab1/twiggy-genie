import asyncio
import json
import logging
import os
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

import httpx2

logger = logging.getLogger(__name__)

TIMEOUT = httpx2.Timeout(60, connect=10)
RETRY_AFTER = 1.0  # seconds


class ModelError(Exception):
    pass


@dataclass
class Provider:
    name: str
    url: str
    api_key: str
    model: str
    options: dict[str, Any] = field(default_factory=dict)


@dataclass
class Reply:
    """One complete answer from the model."""

    message: dict[str, Any]
    provider: str
    input_tokens: int = 0
    output_tokens: int = 0


def providers() -> list[Provider]:
    """The models with a key set, in the order to try them. Both speak OpenAI's chat format."""
    found = []
    if key := os.environ.get("GEMINI_API_KEY"):
        found.append(
            Provider(
                "gemini",
                "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
                key,
                os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite"),
                {"reasoning_effort": "low"},
            )
        )
    if key := os.environ.get("GROQ_API_KEY"):
        found.append(
            Provider(
                "groq",
                "https://api.groq.com/openai/v1/chat/completions",
                key,
                os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b"),
                {"reasoning_effort": "low"},
            )
        )
    return found


def _for_provider(message: dict[str, Any], provider: Provider) -> dict[str, Any]:
    """Gemini needs its thought signatures back. Groq refuses fields it doesn't know."""
    if provider.name == "gemini" or "tool_calls" not in message:
        return message
    calls = [
        {name: value for name, value in call.items() if name != "extra_content"}
        for call in message["tool_calls"]
    ]
    return message | {"tool_calls": calls}


def _add_tool_call(calls: dict[int, dict[str, Any]], delta: dict[str, Any]) -> None:
    """Streaming sends one tool call in pieces that share an index."""
    call = calls.setdefault(
        delta.get("index", len(calls)),
        {"id": "", "type": "function", "function": {"name": "", "arguments": ""}},
    )
    if delta.get("id"):
        call["id"] = delta["id"]
    if delta.get("extra_content"):
        call["extra_content"] = delta["extra_content"]
    function = delta.get("function") or {}
    call["function"]["name"] += function.get("name") or ""
    call["function"]["arguments"] += function.get("arguments") or ""


async def ask(
    provider: Provider, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
) -> AsyncIterator[str | Reply]:
    """Yields text as it arrives, then the whole reply."""
    body = {
        "model": provider.model,
        "messages": [_for_provider(message, provider) for message in messages],
        "tools": tools,
        "stream": True,
        "stream_options": {"include_usage": True},
        **provider.options,
    }
    text = ""
    calls: dict[int, dict[str, Any]] = {}
    usage: dict[str, int] = {}
    try:
        async with (
            httpx2.AsyncClient(timeout=TIMEOUT) as client,
            client.stream(
                "POST",
                provider.url,
                json=body,
                headers={"Authorization": f"Bearer {provider.api_key}"},
            ) as response,
        ):
            if response.status_code != 200:
                details = (await response.aread()).decode(errors="replace")[:500]
                raise ModelError(f"{provider.name} answered {response.status_code}: {details}")
            async for line in response.aiter_lines():
                data = line.removeprefix("data:").strip()
                if not line.startswith("data:") or data == "[DONE]":
                    continue
                chunk = json.loads(data)
                usage = chunk.get("usage") or usage
                for choice in chunk.get("choices", []):
                    delta = choice.get("delta") or {}
                    if delta.get("content"):
                        text += delta["content"]
                        yield delta["content"]
                    for call in delta.get("tool_calls") or []:
                        _add_tool_call(calls, call)
    except (httpx2.HTTPError, json.JSONDecodeError) as error:
        raise ModelError(f"{provider.name} failed: {error!r}") from error

    if not text and not calls:
        raise ModelError(f"{provider.name} sent an empty reply")
    message: dict[str, Any] = {"role": "assistant", "content": text}
    if calls:
        message["tool_calls"] = [calls[index] for index in sorted(calls)]
    yield Reply(
        message,
        provider.name,
        usage.get("prompt_tokens", 0),
        usage.get("completion_tokens", 0),
    )


class Model:
    """Moves to the next provider when one fails, and stays there until the user's next message.

    If they all fail, each gets one more try, since most failures are short.
    """

    def __init__(self) -> None:
        self.providers = providers() * 2

    async def ask(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> AsyncIterator[str | Reply]:
        while self.providers:
            started = False
            try:
                async for part in ask(self.providers[0], messages, tools):
                    started = True
                    yield part
                return
            except ModelError as error:
                logger.warning("%s", error)
                # Text that's already on the screen can't be taken back.
                if started:
                    raise
                failed = self.providers.pop(0)
                if self.providers and self.providers[0] is failed:
                    await asyncio.sleep(RETRY_AFTER)
        raise ModelError("No model is available.")
