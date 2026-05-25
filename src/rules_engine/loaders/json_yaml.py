"""Load rules from JSON or YAML files.

Each rule is a mapping with:
    name: str
    when: str                   # DSL expression
    then:                       # one of:
        set: {key: value, ...}  # assign facts
        # or:
        list of actions, where each action is a mapping like {set: {...}}
    priority: int (optional)
    tags: [str, ...]  (optional)

Example YAML:

    - name: vip_discount
      when: "tier == 'gold' AND total > 100"
      then:
        set:
          discount: 0.2
      priority: 10
      tags: [pricing]
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Mapping

from rules_engine.dsl import dsl
from rules_engine.engine import Rule
from rules_engine.facts import Facts


def load_json(path: str | Path) -> list[Rule]:
    raw = json.loads(Path(path).read_text())
    if not isinstance(raw, list):
        raise ValueError(f"Expected a JSON list of rules, got {type(raw).__name__}")
    return rules_from_dicts(raw)


def load_yaml(path: str | Path) -> list[Rule]:
    try:
        import yaml  # type: ignore[import-untyped]
    except ImportError as e:  # pragma: no cover
        raise ImportError("PyYAML is required for load_yaml") from e
    raw = yaml.safe_load(Path(path).read_text())
    if not isinstance(raw, list):
        raise ValueError(f"Expected a YAML list of rules, got {type(raw).__name__}")
    return rules_from_dicts(raw)


def rules_from_dicts(items: Iterable[Mapping[str, Any]]) -> list[Rule]:
    rules: list[Rule] = []
    for i, item in enumerate(items):
        try:
            rules.append(_one(item))
        except (KeyError, ValueError) as e:
            name = item.get("name", f"<rule #{i}>")
            raise ValueError(f"Invalid rule {name!r}: {e}") from e
    return rules


def _one(item: Mapping[str, Any]) -> Rule:
    name = item["name"]
    when_expr = dsl(item["when"])
    actions = _compile_actions(item["then"])
    priority = int(item.get("priority", 0))
    tags = tuple(item.get("tags", ()))
    return Rule(name=name, when=when_expr, then=actions, priority=priority, tags=tags)


def _compile_actions(spec: Any):
    actions = spec if isinstance(spec, list) else [spec]
    compiled = [_compile_one_action(a) for a in actions]

    def run_all(facts: Facts) -> None:
        for a in compiled:
            a(facts)

    return run_all


def _compile_one_action(spec: Mapping[str, Any]):
    if "set" in spec:
        assignments = dict(spec["set"])

        def do_set(facts: Facts) -> None:
            for k, v in assignments.items():
                facts[k] = v

        return do_set
    if "unset" in spec:
        keys = list(spec["unset"])

        def do_unset(facts: Facts) -> None:
            for k in keys:
                if k in facts:
                    # Facts has no __delitem__; emulate by re-creating data.
                    facts._data.pop(k, None)  # type: ignore[attr-defined]
                    facts._dirty.add(k)  # type: ignore[attr-defined]

        return do_unset
    raise ValueError(f"Unknown action keys: {sorted(spec.keys())}")
