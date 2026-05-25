"""rules-engine: a generic rules engine and embedded process platform.

The package ships two things in one install:

1. A *rules engine* with four rule styles (DSL expressions, JSON/YAML
   declarative rules, decision tables, plugin functions).
2. A *process platform* built on top of it, with four layers:
   - `data_fabric` — RecordTypes over memory / SQLite sources + documents
   - `process`     — ProcessModel, Activities, ProcessEngine + HITL queue
   - `ai`          — model-agnostic providers, skills, agents, doc intel
   - `insight`     — process metrics + a self-contained HTML dashboard
   - `audit`       — append-only event log that every layer emits to
"""

from rules_engine.dsl import dsl
from rules_engine.engine import Engine, ExecutionMode, Rule, RuleSet
from rules_engine.facts import Facts
from rules_engine.registry import registry

__all__ = [
    "Engine",
    "ExecutionMode",
    "Facts",
    "Rule",
    "RuleSet",
    "dsl",
    "registry",
]

__version__ = "0.2.0"
