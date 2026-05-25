"""Agent: a multi-step reasoning loop with bounded tool use.

The Agent runs in a `while step < max_steps:` loop. Each iteration:
  1. Send the conversation to the provider.
  2. If the response has tool_calls, execute each tool, append results,
     and continue.
  3. If the response is text-only, return it.

Tools are plain Python callables wrapped in a `Tool` dataclass that
also carries a JSON schema description for the model.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable

from rules_engine.ai.providers import ChatMessage, ModelProvider


@dataclass
class Tool:
    """One callable the agent may invoke."""

    name: str
    description: str
    parameters: dict[str, Any]   # JSON Schema
    handler: Callable[..., Any]

    def as_provider_dict(self) -> dict[str, Any]:
        """Anthropic/OpenAI-style tool description."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.parameters,
        }


@dataclass
class AgentStep:
    step: int
    response_text: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class AgentResult:
    answer: str
    steps: list[AgentStep] = field(default_factory=list)
    stopped_reason: str = "answer"   # "answer" | "max_steps"


class Agent:
    def __init__(
        self,
        name: str,
        provider: ModelProvider,
        tools: list[Tool] | None = None,
        system: str = "You are a helpful enterprise assistant. Use tools when needed.",
        max_steps: int = 6,
    ) -> None:
        self.name = name
        self.provider = provider
        self.tools = {t.name: t for t in (tools or [])}
        self.system = system
        self.max_steps = max_steps

    def run(self, user_request: str) -> AgentResult:
        messages: list[ChatMessage] = [
            ChatMessage(role="system", content=self.system),
            ChatMessage(role="user", content=user_request),
        ]
        tool_schema = [t.as_provider_dict() for t in self.tools.values()] or None
        steps: list[AgentStep] = []

        for step_no in range(1, self.max_steps + 1):
            resp = self.provider.chat(messages, tools=tool_schema)
            step = AgentStep(step=step_no, response_text=resp.text)
            steps.append(step)

            if not resp.tool_calls:
                return AgentResult(answer=resp.text, steps=steps, stopped_reason="answer")

            # Execute tool calls and feed results back as user messages.
            tool_outputs: list[dict[str, Any]] = []
            for call in resp.tool_calls:
                tool = self.tools.get(call.name)
                if tool is None:
                    output = {"error": f"unknown tool {call.name!r}"}
                else:
                    try:
                        output = {"result": tool.handler(**call.arguments)}
                    except Exception as e:  # noqa: BLE001 - tools may raise anything
                        output = {"error": f"{type(e).__name__}: {e}"}
                tool_outputs.append({"name": call.name, "args": call.arguments, "output": output})

            step.tool_calls = tool_outputs
            messages.append(
                ChatMessage(
                    role="user",
                    content=(
                        "Tool results (JSON):\n"
                        + json.dumps(tool_outputs, default=str)
                        + "\n\nContinue with these results, or give a final answer."
                    ),
                )
            )

        return AgentResult(answer=steps[-1].response_text, steps=steps, stopped_reason="max_steps")
