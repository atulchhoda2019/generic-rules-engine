"""Plugin-function registry.

Use the decorator form to register a Python function as a rule:

    from rules_engine import registry, Engine

    @registry.rule(name="apply_tax", priority=10)
    def apply_tax(facts):
        if facts.get("country") == "US":
            facts["tax"] = facts["subtotal"] * 0.07
            return True
        return False

    engine = Engine(rules=registry.build_rules())

For each plugin function the registry produces a `Rule` whose `when`
unconditionally returns True and whose `then` invokes the function. The
function itself decides what to do (mutate facts or no-op). For cases
where you want a separate condition, pass both `when` and `then`:

    @registry.rule(name="vip", when=lambda f: f.get("tier") == "gold")
    def vip(facts):
        facts["discount"] = 0.2
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

from rules_engine.engine import Rule


PluginFn = Callable[[Any], Any]


@dataclass
class _Registration:
    name: str
    fn: PluginFn
    priority: int = 0
    tags: tuple[str, ...] = ()
    when: Callable[[Mapping[str, Any]], Any] | None = None


@dataclass
class Registry:
    _items: list[_Registration] = field(default_factory=list)

    def rule(
        self,
        name: str | None = None,
        *,
        priority: int = 0,
        tags: tuple[str, ...] = (),
        when: Callable[[Mapping[str, Any]], Any] | None = None,
    ) -> Callable[[PluginFn], PluginFn]:
        def decorator(fn: PluginFn) -> PluginFn:
            self._items.append(
                _Registration(
                    name=name or fn.__name__,
                    fn=fn,
                    priority=priority,
                    tags=tags,
                    when=when,
                )
            )
            return fn

        return decorator

    def clear(self) -> None:
        self._items.clear()

    def build_rules(self) -> list[Rule]:
        rules: list[Rule] = []
        for reg in self._items:
            when = reg.when if reg.when is not None else (lambda _f: True)
            rules.append(
                Rule(
                    name=reg.name,
                    when=when,
                    then=reg.fn,
                    priority=reg.priority,
                    tags=reg.tags,
                )
            )
        return rules


# Module-level singleton for the common case.
registry = Registry()
