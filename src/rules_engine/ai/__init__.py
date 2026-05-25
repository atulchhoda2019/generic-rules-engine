"""AI layer: model-provider-agnostic skills, agents, and document intelligence.

Three building blocks, all sitting on a `ModelProvider` protocol:

- `Skill`      — single-purpose AI tasks (classify, extract, summarize).
- `Agent`      — multi-step reasoning with tool use, bounded by max_steps.
- `DocIntel`   — extract structured fields from documents with confidence
                  thresholds and a HITL fallback hook.
"""

from rules_engine.ai.agents import Agent, AgentResult, Tool
from rules_engine.ai.doc_intel import DocIntel, ExtractionField, ExtractionResult
from rules_engine.ai.providers import (
    AnthropicProvider,
    ChatMessage,
    MockProvider,
    ModelProvider,
    OllamaProvider,
    OpenAIProvider,
)
from rules_engine.ai.skills import ClassifySkill, ExtractSkill, Skill, SummarizeSkill

__all__ = [
    "Agent",
    "AgentResult",
    "AnthropicProvider",
    "ChatMessage",
    "ClassifySkill",
    "DocIntel",
    "ExtractionField",
    "ExtractionResult",
    "ExtractSkill",
    "MockProvider",
    "ModelProvider",
    "OllamaProvider",
    "OpenAIProvider",
    "Skill",
    "SummarizeSkill",
    "Tool",
]
