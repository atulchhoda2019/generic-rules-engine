"""SQLite-backed record source.

Stores all records in a single `records` table with a JSON `fields`
column. Filtering uses Query.apply() in Python after pulling rows of
the matching record_type — fine for thousands of rows, the SQL-side
optimizations are left as an extension.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable, Iterator

from rules_engine.data_fabric.query import Query
from rules_engine.data_fabric.record import Record


SCHEMA = """
CREATE TABLE IF NOT EXISTS records (
    record_type TEXT NOT NULL,
    id          TEXT NOT NULL,
    fields_json TEXT NOT NULL,
    updated_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (record_type, id)
);
CREATE INDEX IF NOT EXISTS records_type ON records(record_type);
"""


class SQLiteSource:
    def __init__(self, path: str | Path, record_type: str) -> None:
        self.path = str(path)
        self.record_type = record_type
        self._init()

    def _init(self) -> None:
        with self._conn() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    # --- Source contract ----------------------------------------------
    def get(self, record_id: str) -> Record | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT fields_json FROM records WHERE record_type=? AND id=?",
                (self.record_type, record_id),
            ).fetchone()
        if not row:
            return None
        return Record(record_type=self.record_type, id=record_id, fields=json.loads(row[0]))

    def list(self, query: Query | None = None) -> Iterable[Record]:
        with self._conn() as conn:
            cursor = conn.execute(
                "SELECT id, fields_json FROM records WHERE record_type=?",
                (self.record_type,),
            )
            rows = [(rid, json.loads(fj)) for rid, fj in cursor.fetchall()]
        records = [
            Record(record_type=self.record_type, id=rid, fields=fields)
            for rid, fields in rows
        ]
        if query is None:
            return records
        # Apply filters/order/limit in Python.
        as_dicts = [{"_id": r.id, **r.fields} for r in records]
        kept = {d["_id"] for d in query.apply(as_dicts)}
        ordered = query.apply(as_dicts)
        ordered_ids = [d["_id"] for d in ordered]
        by_id = {r.id: r for r in records}
        return [by_id[i] for i in ordered_ids if i in kept]

    def upsert(self, record: Record) -> Record:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO records (record_type, id, fields_json)
                VALUES (?, ?, ?)
                ON CONFLICT(record_type, id)
                DO UPDATE SET fields_json = excluded.fields_json,
                              updated_at = CURRENT_TIMESTAMP
                """,
                (self.record_type, record.id, json.dumps(record.fields)),
            )
        return record

    def delete(self, record_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute(
                "DELETE FROM records WHERE record_type=? AND id=?",
                (self.record_type, record_id),
            )
            return cur.rowcount > 0
