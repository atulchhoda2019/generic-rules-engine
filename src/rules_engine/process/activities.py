"""Activity types: the things that happen inside a process.

All activities share the same shape — `id`, `name`, and a `run(ctx) ->
ActivityResult` method. The engine doesn't care whether an activity is
a Python script, a rule set, an AI skill, an agent, or a human task; it
just calls run() and emits an audit event.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Protocol, runtime_checkable

from rules_engine.ai.agents import Agent
from rules_engine.ai.skills import Skill
from rules_engine.engine import Engine as RulesEngine


@dataclass
class ActivityResult:
    output: dict[str, Any] = field(default_factory=dict)
    suspended: bool = False     # True for HumanTask: engine pauses until resumed
    next_activity: str | None = None   # Optional override of normal transitions


@runtime_checkable
class Activity(Protocol):
    id: str
    name: str
    def run(self, ctx: dict[str, Any]) -> ActivityResult: ...


# ---------------------------------------------------------------------------
# ScriptActivity: arbitrary Python.
# ---------------------------------------------------------------------------


@dataclass
class ScriptActivity:
    id: str
    name: str
    handler: Callable[[dict[str, Any]], dict[str, Any] | None]

    def run(self, ctx: dict[str, Any]) -> ActivityResult:
        result = self.handler(ctx) or {}
        return ActivityResult(output=result)


# ---------------------------------------------------------------------------
# RuleActivity: a sub-RuleSet evaluated against the process context.
# ---------------------------------------------------------------------------


@dataclass
class RuleActivity:
    id: str
    name: str
    engine: RulesEngine

    def run(self, ctx: dict[str, Any]) -> ActivityResult:
        from rules_engine.facts import Facts
        facts = Facts(ctx)
        _, fired = self.engine.run(facts)
        # Merge mutated facts back into ctx via the result so the engine
        # can update its main context.
        return ActivityResult(output={**facts.as_dict(), "_fired": [f.name for f in fired]})


# ---------------------------------------------------------------------------
# AISkillActivity: invoke a Skill.
# ---------------------------------------------------------------------------


@dataclass
class AISkillActivity:
    id: str
    name: str
    skill: Skill
    input_key: str = "text"             # ctx key holding the skill input value
    output_key: str = "skill_result"    # ctx key for the result
    skill_input_arg: str = "text"       # kwarg name to pass to the skill

    def run(self, ctx: dict[str, Any]) -> ActivityResult:
        value = self.skill.run(**{self.skill_input_arg: ctx[self.input_key]})
        return ActivityResult(output={self.output_key: value})


# ---------------------------------------------------------------------------
# AgentActivity: invoke an Agent.
# ---------------------------------------------------------------------------


@dataclass
class AgentActivity:
    id: str
    name: str
    agent: Agent
    prompt_template: str                # uses str.format(**ctx)
    output_key: str = "agent_answer"

    def run(self, ctx: dict[str, Any]) -> ActivityResult:
        prompt = self.prompt_template.format(**ctx)
        result = self.agent.run(prompt)
        return ActivityResult(
            output={
                self.output_key: result.answer,
                f"{self.output_key}_steps": len(result.steps),
                f"{self.output_key}_stopped": result.stopped_reason,
            }
        )


# ---------------------------------------------------------------------------
# Gateway: explicit branching node (just a script with a meaningful name).
# ---------------------------------------------------------------------------


@dataclass
class Gateway:
    id: str
    name: str
    # ProcessModel.transitions on this id should carry conditions.

    def run(self, ctx: dict[str, Any]) -> ActivityResult:
        return ActivityResult()


# ---------------------------------------------------------------------------
# HumanTask: suspends the process until the HITL queue resolves it.
# ---------------------------------------------------------------------------


@dataclass
class HumanTask:
    id: str
    name: str
    queue: Any                          # rules_engine.process.hitl.HITLQueue
    assignee_role: str = "any"
    payload_keys: tuple[str, ...] = ()

    def run(self, ctx: dict[str, Any]) -> ActivityResult:
        # Queue the task and suspend. The engine will record the task id
        # in the instance and stop. Resume via engine.resume(task_id, output).
        task = self.queue.enqueue(
            activity_id=self.id,
            assignee_role=self.assignee_role,
            payload={k: ctx.get(k) for k in self.payload_keys},
        )
        return ActivityResult(output={"_human_task_id": task.id}, suspended=True)
