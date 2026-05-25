"""In-memory record source. Fastest, no persistence."""

from __future__ import annotations

from typing import Iterable

from rules_engine.data_fabric.query import Query
from rules_engine.data_fabric.record import Record


class MemorySource:
    def __init__(self) -> None:
        self._rows: dict[str, Record] = {}

    def get(self, record_id: str) -> Record | None:
        return self._rows.get(record_id)

    def list(self, query: Query | None = None) -> Iterable[Record]:
        if query is None:
            yield from self._rows.values()
            return
        rows = [
            {"_id": r.id, **r.fields} for r in self._rows.values()
        ]
        for filtered in query.apply(rows):
            yield self._rows[filtered["_id"]]

    def upsert(self, record: Record) -> Record:
        self._rows[record.id] = record
        return record

    def delete(self, record_id: str) -> bool:
        return self._rows.pop(record_id, None) is not None
