"""ModelProvider protocol + adapters for Anthropic, OpenAI, Ollama, and a Mock.

The platform stays model-agnostic: any provider that can take a list of
`ChatMessage` and produce a string (and optionally tool calls) is good
enough. Adapters wrap the vendor SDKs lazily so this package doesn't
require any of them to be installed.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol, runtime_checkable


@dataclass
class ChatMessage:
    role: str          # "system" | "user" | "assistant" | "tool"
    content: str
    tool_call_id: str | None = None
    name: str | None = None


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class ProviderResponse:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    raw: Any = None


@runtime_checkable
class ModelProvider(Protocol):
    """The only contract the rest of the platform depends on."""

    name: str

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 1024,
        temperature: float = 0.0,
    ) -> ProviderResponse: ...


# ---------------------------------------------------------------------------
# Mock: deterministic, no network. Used in tests and offline demos.
# ---------------------------------------------------------------------------


class MockProvider:
    """A scripted provider for tests and offline demos.

    Construct with a list of responses (strings or ProviderResponse) or a
    callable that produces them. Each .chat() pops the next response.
    """

    name = "mock"

    def __init__(
        self,
        responses: list[str | ProviderResponse] | Callable[[list[ChatMessage]], ProviderResponse],
    ) -> None:
        self._responses = responses
        self._idx = 0

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 1024,
        temperature: float = 0.0,
    ) -> ProviderResponse:
        if callable(self._responses):
            return self._responses(messages)
        if self._idx >= len(self._responses):
            raise RuntimeError("MockProvider ran out of scripted responses")
        item = self._responses[self._idx]
        self._idx += 1
        if isinstance(item, ProviderResponse):
            return item
        return ProviderResponse(text=item)


# ---------------------------------------------------------------------------
# Anthropic adapter (default).
# ---------------------------------------------------------------------------


class AnthropicProvider:
    """Adapter for Anthropic's Messages API.

    Loads `anthropic` lazily; raises a clear error if the SDK or
    `ANTHROPIC_API_KEY` is missing.
    """

    name = "anthropic"

    def __init__(self, model: str = "claude-haiku-4-5-20251001", api_key: str | None = None) -> None:
        self.model = model
        self._api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        self._client: Any | None = None

    def _ensure_client(self) -> Any:
        if self._client is not None:
            return self._client
        try:
            import anthropic  # type: ignore[import-not-found]
        except ImportError as e:
            raise RuntimeError(
                "AnthropicProvider needs the `anthropic` package. "
                "Install it with `pip install anthropic`."
            ) from e
        if not self._api_key:
            raise RuntimeError(
                "AnthropicProvider needs an API key (env ANTHROPIC_API_KEY or constructor arg)."
            )
        self._client = anthropic.Anthropic(api_key=self._api_key)
        return self._client

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 1024,
        temperature: float = 0.0,
    ) -> ProviderResponse:
        client = self._ensure_client()
        system_text = "\n\n".join(m.content for m in messages if m.role == "system")
        body_messages = [
            {"role": m.role, "content": m.content}
            for m in messages
            if m.role in ("user", "assistant")
        ]
        kwargs: dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": body_messages,
        }
        if system_text:
            kwargs["system"] = system_text
        if tools:
            kwargs["tools"] = tools
        resp = client.messages.create(**kwargs)

        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []
        for block in resp.content:
            btype = getattr(block, "type", None)
            if btype == "text":
                text_parts.append(block.text)
            elif btype == "tool_use":
                tool_calls.append(
                    ToolCall(id=block.id, name=block.name, arguments=dict(block.input))
                )
        return ProviderResponse(text="\n".join(text_parts), tool_calls=tool_calls, raw=resp)


# ---------------------------------------------------------------------------
# OpenAI adapter.
# ---------------------------------------------------------------------------


class OpenAIProvider:
    name = "openai"

    def __init__(self, model: str = "gpt-4o-mini", api_key: str | None = None) -> None:
        self.model = model
        self._api_key = api_key or os.environ.get("OPENAI_API_KEY")
        self._client: Any | None = None

    def _ensure_client(self) -> Any:
        if self._client is not None:
            return self._client
        try:
            from openai import OpenAI  # type: ignore[import-not-found]
        except ImportError as e:
            raise RuntimeError(
                "OpenAIProvider needs the `openai` package. Install with `pip install openai`."
            ) from e
        if not self._api_key:
            raise RuntimeError("OpenAIProvider needs OPENAI_API_KEY.")
        self._client = OpenAI(api_key=self._api_key)
        return self._client

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 1024,
        temperature: float = 0.0,
    ) -> ProviderResponse:
        client = self._ensure_client()
        body = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if tools:
            body["tools"] = tools
        resp = client.chat.completions.create(**body)
        choice = resp.choices[0]
        text = choice.message.content or ""
        tool_calls: list[ToolCall] = []
        for tc in (choice.message.tool_calls or []):
            tool_calls.append(
                ToolCall(
                    id=tc.id,
                    name=tc.function.name,
                    arguments=json.loads(tc.function.arguments or "{}"),
                )
            )
        return ProviderResponse(text=text, tool_calls=tool_calls, raw=resp)


# ---------------------------------------------------------------------------
# Ollama adapter (local).
# ---------------------------------------------------------------------------


class OllamaProvider:
    name = "ollama"

    def __init__(self, model: str = "llama3.2", host: str = "http://localhost:11434") -> None:
        self.model = model
        self.host = host

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        tools: list[dict[str, Any]] | None = None,
        max_tokens: int = 1024,
        temperature: float = 0.0,
    ) -> ProviderResponse:
        try:
            import urllib.request
        except ImportError as e:  # pragma: no cover
            raise RuntimeError("Ollama provider needs the stdlib urllib") from e
        payload = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "options": {"temperature": temperature, "num_predict": max_tokens},
            "stream": False,
        }
        req = urllib.request.Request(
            f"{self.host}/api/chat",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req) as resp:
            body = json.loads(resp.read())
        return ProviderResponse(text=body.get("message", {}).get("content", ""), raw=body)
