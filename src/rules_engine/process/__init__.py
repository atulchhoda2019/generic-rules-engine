"""Process: the deterministic spine of the platform.

A `ProcessModel` is a graph of `Activity` nodes connected by
`Transition`s. The `ProcessEngine` executes a model, producing a
`ProcessInstance` (state machine) and emitting `AuditEvent`s for every
step. Activities can be deterministic (Script, Rule), AI-driven (AISkill,
Agent), or wait for a human (HumanTask via the HITL queue).
"""

from rules_engine.process.activities import (
    Activity,
    ActivityResult,
    AgentActivity,
    AISkillActivity,
    Gateway,
    HumanTask,
    RuleActivity,
    ScriptActivity,
)
from rules_engine.process.engine import ProcessEngine, ProcessFuture
from rules_engine.process.hitl import HITLQueue, HumanTaskRecord
from rules_engine.process.instance import ProcessInstance, ProcessStatus
from rules_engine.process.model import ProcessModel, Transition

__all__ = [
    "Activity",
    "ActivityResult",
    "AgentActivity",
    "AISkillActivity",
    "Gateway",
    "HITLQueue",
    "HumanTask",
    "HumanTaskRecord",
    "ProcessEngine",
    "ProcessFuture",
    "ProcessInstance",
    "ProcessModel",
    "ProcessStatus",
    "RuleActivity",
    "ScriptActivity",
    "Transition",
]
