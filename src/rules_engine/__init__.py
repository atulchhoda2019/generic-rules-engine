"""rules-engine: a small generic rules engine with four rule styles."""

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

__version__ = "0.1.0"
