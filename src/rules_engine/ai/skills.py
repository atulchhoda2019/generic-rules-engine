"""AI Skills: small, single-purpose AI capabilities.

A Skill takes typed inputs, builds a prompt, calls a `ModelProvider`,
and returns a typed result. Skills are designed to slot into a
`process` activity (see `rules_engine.process.activities.AISkillActivity`).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from rules_engine.ai.providers import ChatMessage, ModelProvider


@dataclass
class Skill:
    """Base class. Subclasses define `_build_messages` and `_parse`."""

    name: str
    provider: ModelProvider

    def run(self, **inputs: Any) -> Any:
        messages = self._build_messages(**inputs)
        response = self.provider.chat(messages)
        return self._parse(response.text)

    # Subclasses override:
    def _build_messages(self, **inputs: Any) -> list[ChatMessage]:  # pragma: no cover
        raise NotImplementedError

    def _parse(self, response_text: str) -> Any:  # pragma: no cover
        raise NotImplementedError


class ClassifySkill(Skill):
    """Pick one label from a fixed set."""

    def __init__(self, name: str, provider: ModelProvider, labels: list[str]) -> None:
        super().__init__(name=name, provider=provider)
        self.labels = labels

    def _build_messages(self, *, text: str, **_: Any) -> list[ChatMessage]:  # type: ignore[override]
        return [
            ChatMessage(
                role="system",
                content=(
                    "You classify the user's text into exactly one of these labels: "
                    + ", ".join(self.labels)
                    + ". Reply with only the label, no punctuation, no explanation."
                ),
            ),
            ChatMessage(role="user", content=text),
        ]

    def _parse(self, response_text: str) -> str:
        cleaned = response_text.strip().split("\n")[0].strip().strip(".").strip()
        # Tolerant match: case-insensitive, allow leading punctuation.
        for label in self.labels:
            if label.lower() == cleaned.lower():
                return label
        # Fallback: first label that appears anywhere in the response.
        for label in self.labels:
            if label.lower() in response_text.lower():
                return label
        raise ValueError(f"Classifier returned unknown label: {response_text!r}")


class ExtractSkill(Skill):
    """Extract a JSON object matching a JSON-Schema-ish dict of fields."""

    def __init__(self, name: str, provider: ModelProvider, fields: dict[str, str]) -> None:
        super().__init__(name=name, provider=provider)
        self.fields = fields  # field_name -> short description

    def _build_messages(self, *, text: str, **_: Any) -> list[ChatMessage]:  # type: ignore[override]
        schema_desc = "\n".join(f"- {k}: {v}" for k, v in self.fields.items())
        return [
            ChatMessage(
                role="system",
                content=(
                    "Extract the following fields from the user's text and reply with a "
                    "single JSON object using exactly these keys. If a field is missing, "
                    "set it to null.\n\nFields:\n" + schema_desc
                ),
            ),
            ChatMessage(role="user", content=text),
        ]

    def _parse(self, response_text: str) -> dict[str, Any]:
        # Strip any code-fence wrapping the model may have added.
        match = re.search(r"\{.*\}", response_text, re.DOTALL)
        if not match:
            raise ValueError(f"ExtractSkill: no JSON object in response: {response_text!r}")
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError as e:
            raise ValueError(f"ExtractSkill: invalid JSON: {e.msg}") from e


class SummarizeSkill(Skill):
    """Return a short summary string."""

    def __init__(self, name: str, provider: ModelProvider, max_words: int = 60) -> None:
        super().__init__(name=name, provider=provider)
        self.max_words = max_words

    def _build_messages(self, *, text: str, **_: Any) -> list[ChatMessage]:  # type: ignore[override]
        return [
            ChatMessage(
                role="system",
                content=(
                    f"Summarize the user's text in at most {self.max_words} words. "
                    "Plain prose, no bullet points."
                ),
            ),
            ChatMessage(role="user", content=text),
        ]

    def _parse(self, response_text: str) -> str:
        return response_text.strip()
