"""Document intelligence: extract structured fields with a confidence gate.

Modeled on Appian's DocCenter. Each field can have an independent
confidence; anything below `threshold` is routed to a HITL callback
(typically a human-task queue) instead of being trusted automatically.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable

from rules_engine.ai.providers import ChatMessage, ModelProvider
from rules_engine.data_fabric.documents import Document


@dataclass
class ExtractionField:
    name: str
    description: str
    required: bool = False


@dataclass
class ExtractedValue:
    value: Any
    confidence: float


@dataclass
class ExtractionResult:
    document_id: str
    values: dict[str, ExtractedValue] = field(default_factory=dict)
    needs_review: list[str] = field(default_factory=list)

    def as_facts(self) -> dict[str, Any]:
        return {k: v.value for k, v in self.values.items()}

    @property
    def auto_approved(self) -> bool:
        return not self.needs_review


HITLCallback = Callable[[Document, ExtractionResult], None]


class DocIntel:
    def __init__(
        self,
        provider: ModelProvider,
        fields: list[ExtractionField],
        *,
        threshold: float = 0.85,
        hitl_callback: HITLCallback | None = None,
    ) -> None:
        self.provider = provider
        self.fields = fields
        self.threshold = threshold
        self.hitl_callback = hitl_callback

    def extract(self, document: Document) -> ExtractionResult:
        text = document.extracted_text or document.raw_bytes.decode("utf-8", errors="replace")
        messages = self._build_messages(text)
        resp = self.provider.chat(messages)
        parsed = self._parse(resp.text)

        result = ExtractionResult(document_id=document.id)
        for f in self.fields:
            raw = parsed.get(f.name, {})
            value = raw.get("value") if isinstance(raw, dict) else raw
            confidence = (
                float(raw.get("confidence", 1.0)) if isinstance(raw, dict) else 1.0
            )
            result.values[f.name] = ExtractedValue(value=value, confidence=confidence)
            if value is None and f.required:
                result.needs_review.append(f.name)
            elif confidence < self.threshold:
                result.needs_review.append(f.name)

        if result.needs_review and self.hitl_callback:
            self.hitl_callback(document, result)
        return result

    def _build_messages(self, text: str) -> list[ChatMessage]:
        schema = "\n".join(
            f"- {f.name} ({'required' if f.required else 'optional'}): {f.description}"
            for f in self.fields
        )
        return [
            ChatMessage(
                role="system",
                content=(
                    "Extract the listed fields from the document. Reply with a single JSON "
                    "object. For each field, use the shape "
                    '{\"value\": <extracted>, \"confidence\": <0.0-1.0>}. '
                    "If a field is genuinely absent, set value to null with confidence 0. "
                    "Be conservative on confidence: only above 0.9 when the literal text is unambiguous.\n\n"
                    "Fields:\n" + schema
                ),
            ),
            ChatMessage(role="user", content=text),
        ]

    def _parse(self, text: str) -> dict[str, Any]:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return {}
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return {}
