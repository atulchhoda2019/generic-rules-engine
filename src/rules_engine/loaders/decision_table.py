"""Load rules from a decision table.

A decision table is a 2-D table where each row is one rule. Column
headers carry a prefix telling the loader what the column means:

    when:<fact>      # condition; cell value compared to the fact.
                     # Cells may be:
                     #   "*"           wildcard (always matches)
                     #   "> 100"       inequality
                     #   "<= 5"
                     #   "in [a, b]"   membership
                     #   "USA"         literal equality
    set:<fact>       # action: set fact to the literal value of the cell
    name             # optional rule name (defaults to "row_<N>")
    priority         # optional integer priority

Cells in `set:` columns are parsed as JSON if possible, else kept as
strings.

Supported input: list-of-lists (header + rows) or CSV file.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any, Iterable, Sequence

from rules_engine.engine import Rule
from rules_engine.facts import Facts


_OP_PATTERN = re.compile(r"^\s*(?P<op>>=|<=|==|!=|>|<|in)\s*(?P<rhs>.+)$")


def load_decision_table(path: str | Path) -> list[Rule]:
    rows = list(csv.reader(Path(path).read_text().splitlines()))
    if not rows:
        return []
    return rules_from_table(rows)


def rules_from_table(rows: Sequence[Sequence[str]]) -> list[Rule]:
    if len(rows) < 2:
        return []
    header = [h.strip() for h in rows[0]]
    rules: list[Rule] = []
    for i, raw_row in enumerate(rows[1:], start=1):
        row = [c.strip() for c in raw_row]
        if not any(row):
            continue
        rules.append(_build_rule(header, row, default_name=f"row_{i}"))
    return rules


def _build_rule(header: Sequence[str], row: Sequence[str], default_name: str) -> Rule:
    conditions: list = []
    set_pairs: list[tuple[str, Any]] = []
    name = default_name
    priority = 0
    for col, cell in zip(header, row):
        if col == "name":
            if cell:
                name = cell
        elif col == "priority":
            if cell:
                priority = int(cell)
        elif col.startswith("when:"):
            fact = col[len("when:"):]
            cond = _compile_cell(fact, cell)
            if cond is not None:
                conditions.append(cond)
        elif col.startswith("set:"):
            fact = col[len("set:"):]
            set_pairs.append((fact, _parse_value(cell)))
        elif col:
            raise ValueError(f"Unknown column header: {col!r}")

    def when(facts):
        return all(c(facts) for c in conditions)

    def then(facts: Facts) -> None:
        for k, v in set_pairs:
            facts[k] = v

    return Rule(name=name, when=when, then=then, priority=priority)


def _compile_cell(fact: str, cell: str):
    cell = cell.strip()
    if cell == "" or cell == "*":
        return None  # wildcard
    m = _OP_PATTERN.match(cell)
    if m:
        op = m.group("op")
        rhs_raw = m.group("rhs").strip()
        if op == "in":
            rhs_list = _parse_list(rhs_raw)
            return lambda f, fact=fact, rhs=rhs_list: f.get(fact) in rhs
        rhs = _parse_value(rhs_raw)
        return _comparator(fact, op, rhs)
    # Plain equality.
    rhs = _parse_value(cell)
    return lambda f, fact=fact, rhs=rhs: f.get(fact) == rhs


def _comparator(fact: str, op: str, rhs: Any):
    if op == ">":
        return lambda f, fact=fact, rhs=rhs: f.get(fact) is not None and f.get(fact) > rhs
    if op == ">=":
        return lambda f, fact=fact, rhs=rhs: f.get(fact) is not None and f.get(fact) >= rhs
    if op == "<":
        return lambda f, fact=fact, rhs=rhs: f.get(fact) is not None and f.get(fact) < rhs
    if op == "<=":
        return lambda f, fact=fact, rhs=rhs: f.get(fact) is not None and f.get(fact) <= rhs
    if op == "==":
        return lambda f, fact=fact, rhs=rhs: f.get(fact) == rhs
    if op == "!=":
        return lambda f, fact=fact, rhs=rhs: f.get(fact) != rhs
    raise ValueError(f"Unsupported operator: {op}")


def _parse_value(raw: str) -> Any:
    raw = raw.strip()
    if (raw.startswith('"') and raw.endswith('"')) or (raw.startswith("'") and raw.endswith("'")):
        return raw[1:-1]
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def _parse_list(raw: str) -> list[Any]:
    raw = raw.strip()
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1]
    else:
        inner = raw
    parts = [p.strip() for p in inner.split(",") if p.strip()]
    return [_parse_value(p) for p in parts]


def iter_table(rows: Iterable[Iterable[str]]) -> list[list[str]]:
    """Helper for tests that want to build tables in-line."""
    return [[str(c) for c in r] for r in rows]
