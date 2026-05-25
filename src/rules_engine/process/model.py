"""ProcessModel: a graph of activities and transitions."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Mapping


@dataclass(frozen=True)
class Transition:
    """An edge from one activity to another, optionally guarded by a condition."""

    target: str
    condition: Callable[[Mapping], bool] | None = None
    label: str = ""

    def is_open(self, ctx: Mapping) -> bool:
        return True if self.condition is None else bool(self.condition(ctx))


@dataclass
class ProcessModel:
    name: str
    start_activity: str
    activities: dict[str, "object"] = field(default_factory=dict)   # Activity protocol
    transitions: dict[str, list[Transition]] = field(default_factory=dict)

    def add(self, activity: "object", transitions: list[Transition] | None = None) -> ProcessModel:
        aid = activity.id  # type: ignore[attr-defined]
        self.activities[aid] = activity
        if transitions:
            self.transitions[aid] = list(transitions)
        return self

    def goto(self, source_id: str, target_id: str, *,
             condition: Callable[[Mapping], bool] | None = None,
             label: str = "") -> ProcessModel:
        self.transitions.setdefault(source_id, []).append(
            Transition(target=target_id, condition=condition, label=label)
        )
        return self

    def next_activity_id(self, current_id: str, ctx: Mapping) -> str | None:
        for t in self.transitions.get(current_id, []):
            if t.is_open(ctx):
                return t.target
        return None
