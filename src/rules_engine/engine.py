"""Engine, Rule, RuleSet, ExecutionMode.

The core is intentionally tiny: a `Rule` is a `(name, when, then)` triple,
and the engine just evaluates `when` and runs `then` according to the
selected `ExecutionMode`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Iterable, Mapping

from rules_engine.facts import Facts


Condition = Callable[[Mapping[str, Any]], Any]
Action = Callable[[Facts], None]


@dataclass(frozen=True)
class Rule:
    """A single rule.

    `when` is any callable that returns truthy/falsy when called with a
    facts mapping. `then` is any callable invoked with the `Facts`
    container when `when` is truthy. `priority` controls execution order
    (higher first); ties broken by insertion order.
    """

    name: str
    when: Condition
    then: Action
    priority: int = 0
    tags: tuple[str, ...] = field(default_factory=tuple)


class ExecutionMode(str, Enum):
    """How the engine walks the rule list.

    - ``FIRST_MATCH``: stop after the first matching rule fires.
    - ``ALL_MATCH``: fire every matching rule once, in priority order.
    - ``UNTIL_STABLE``: re-evaluate until a full pass causes no fact
      changes. Useful for forward-chaining.
    """

    FIRST_MATCH = "first_match"
    ALL_MATCH = "all_match"
    UNTIL_STABLE = "until_stable"


@dataclass
class FiredRule:
    """Record of a rule that fired during an `Engine.run()` call."""

    name: str
    pass_number: int


class RuleSet:
    """A named collection of rules."""

    def __init__(self, name: str = "default", rules: Iterable[Rule] = ()) -> None:
        self.name = name
        self._rules: list[Rule] = list(rules)

    def add(self, rule: Rule) -> None:
        self._rules.append(rule)

    def extend(self, rules: Iterable[Rule]) -> None:
        self._rules.extend(rules)

    def __iter__(self):  # type: ignore[override]
        return iter(self.sorted())

    def __len__(self) -> int:
        return len(self._rules)

    def sorted(self) -> list[Rule]:
        # Stable sort by -priority so insertion order breaks ties.
        return [r for _, r in sorted(enumerate(self._rules), key=lambda p: (-p[1].priority, p[0]))]


class Engine:
    """Top-level entry point.

    Wraps a `RuleSet` and a chosen `ExecutionMode`. Most callers will
    just `engine.add(rule)` and `engine.run(facts)`.
    """

    def __init__(
        self,
        rules: Iterable[Rule] = (),
        mode: ExecutionMode = ExecutionMode.ALL_MATCH,
        max_passes: int = 50,
    ) -> None:
        self._ruleset = RuleSet(rules=rules)
        self.mode = mode
        self.max_passes = max_passes

    def add(self, rule: Rule) -> None:
        self._ruleset.add(rule)

    def extend(self, rules: Iterable[Rule]) -> None:
        self._ruleset.extend(rules)

    @property
    def rules(self) -> list[Rule]:
        return self._ruleset.sorted()

    def run(self, facts: Facts | Mapping[str, Any]) -> tuple[Facts, list[FiredRule]]:
        """Execute the rules against `facts`.

        Returns the (possibly mutated) `Facts` and the audit trail of
        rules that fired.
        """
        f = facts if isinstance(facts, Facts) else Facts(facts)
        fired: list[FiredRule] = []

        if self.mode is ExecutionMode.FIRST_MATCH:
            for rule in self._ruleset.sorted():
                if rule.when(f):
                    rule.then(f)
                    fired.append(FiredRule(rule.name, pass_number=1))
                    break
            return f, fired

        if self.mode is ExecutionMode.ALL_MATCH:
            for rule in self._ruleset.sorted():
                if rule.when(f):
                    rule.then(f)
                    fired.append(FiredRule(rule.name, pass_number=1))
            return f, fired

        # UNTIL_STABLE: forward chain. Re-run until no fact changes.
        for pass_no in range(1, self.max_passes + 1):
            f.clear_dirty()
            any_fired_this_pass = False
            for rule in self._ruleset.sorted():
                if rule.when(f):
                    rule.then(f)
                    fired.append(FiredRule(rule.name, pass_number=pass_no))
                    any_fired_this_pass = True
            if not any_fired_this_pass or not f.dirty_keys():
                return f, fired
        raise RuntimeError(
            f"Engine did not stabilize within {self.max_passes} passes "
            f"(mode=UNTIL_STABLE). Consider raising max_passes or checking for "
            f"oscillating rules."
        )
