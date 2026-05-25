"""Minimal query DSL for the Data Fabric.

Intentionally small: filter by equality/inequality, limit, order_by.
Each Source decides how to honor the query (in-memory filter, SQL
WHERE, REST query string, etc.).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable


@dataclass(frozen=True)
class Filter:
    field: str
    op: str  # ==, !=, >, >=, <, <=, in
    value: Any

    def matches(self, fields: dict[str, Any]) -> bool:
        actual = fields.get(self.field)
        if self.op == "==":
            return actual == self.value
        if self.op == "!=":
            return actual != self.value
        if self.op == ">":
            return actual is not None and actual > self.value
        if self.op == ">=":
            return actual is not None and actual >= self.value
        if self.op == "<":
            return actual is not None and actual < self.value
        if self.op == "<=":
            return actual is not None and actual <= self.value
        if self.op == "in":
            return actual in self.value
        raise ValueError(f"Unknown operator: {self.op}")


@dataclass
class Query:
    filters: list[Filter] = field(default_factory=list)
    order_by_field: str | None = None
    descending: bool = False
    limit_n: int | None = None

    # --- Builder helpers ----------------------------------------------
    def where(self, field: str, op: str, value: Any) -> Query:
        self.filters.append(Filter(field, op, value))
        return self

    def eq(self, field: str, value: Any) -> Query:
        return self.where(field, "==", value)

    def gt(self, field: str, value: Any) -> Query:
        return self.where(field, ">", value)

    def gte(self, field: str, value: Any) -> Query:
        return self.where(field, ">=", value)

    def lt(self, field: str, value: Any) -> Query:
        return self.where(field, "<", value)

    def lte(self, field: str, value: Any) -> Query:
        return self.where(field, "<=", value)

    def is_in(self, field: str, values: Iterable[Any]) -> Query:
        return self.where(field, "in", list(values))

    def order_by(self, field: str, descending: bool = False) -> Query:
        self.order_by_field = field
        self.descending = descending
        return self

    def limit(self, n: int) -> Query:
        self.limit_n = n
        return self

    # --- Apply in Python (used by MemorySource) -----------------------
    def apply(self, records: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
        rows = [r for r in records if all(f.matches(r) for f in self.filters)]
        if self.order_by_field is not None:
            rows.sort(key=lambda r: r.get(self.order_by_field), reverse=self.descending)
        if self.limit_n is not None:
            rows = rows[: self.limit_n]
        return rows
