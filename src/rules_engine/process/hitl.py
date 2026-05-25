"""HITLQueue: human-task queue, SQLite-backed.

Used by HumanTask activities. Each enqueued task records the process,
the assignee role, and a payload snapshot. A reviewer claims a task,
completes it with an output dict, and the engine's resume() picks it up.
"""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator


@dataclass
class HumanTaskRecord:
    id: str
    activity_id: str
    process_id: str | None
    assignee_role: str
    payload: dict[str, Any]
    status: str               # pending | claimed | completed | cancelled
    claimed_by: str | None = None
    output: dict[str, Any] = field(default_factory=dict)
    enqueued_at: float = field(default_factory=time.time)
    completed_at: float | None = None


_SCHEMA = """
CREATE TABLE IF NOT EXISTS human_tasks (
    id            TEXT PRIMARY KEY,
    activity_id   TEXT NOT NULL,
    process_id    TEXT,
    assignee_role TEXT NOT NULL,
    payload_json  TEXT NOT NULL,
    status        TEXT NOT NULL,
    claimed_by    TEXT,
    output_json   TEXT,
    enqueued_at   REAL NOT NULL,
    completed_at  REAL
);
CREATE INDEX IF NOT EXISTS human_tasks_status ON human_tasks(status);
"""


class HITLQueue:
    """SQLite-backed human-task queue. Pass `:memory:` for tests."""

    def __init__(self, path: str | Path = ":memory:") -> None:
        self.path = str(path)
        # For :memory: keep a single persistent connection so tables survive.
        self._memory = self.path == ":memory:"
        self._conn_singleton: sqlite3.Connection | None = None
        with self._conn() as conn:
            conn.executescript(_SCHEMA)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        if self._memory:
            if self._conn_singleton is None:
                self._conn_singleton = sqlite3.connect(self.path)
            try:
                yield self._conn_singleton
                self._conn_singleton.commit()
            finally:
                pass
            return
        conn = sqlite3.connect(self.path)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    # --- enqueue / claim / complete ----------------------------------
    def enqueue(
        self,
        *,
        activity_id: str,
        assignee_role: str,
        payload: dict[str, Any],
        process_id: str | None = None,
    ) -> HumanTaskRecord:
        task_id = str(uuid.uuid4())
        record = HumanTaskRecord(
            id=task_id,
            activity_id=activity_id,
            process_id=process_id,
            assignee_role=assignee_role,
            payload=payload,
            status="pending",
        )
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO human_tasks
                    (id, activity_id, process_id, assignee_role, payload_json,
                     status, claimed_by, output_json, enqueued_at, completed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.id, record.activity_id, record.process_id,
                    record.assignee_role, json.dumps(record.payload),
                    record.status, None, None,
                    record.enqueued_at, None,
                ),
            )
        return record

    def claim(self, task_id: str, user: str) -> HumanTaskRecord:
        with self._conn() as conn:
            conn.execute(
                "UPDATE human_tasks SET status='claimed', claimed_by=? WHERE id=? AND status='pending'",
                (user, task_id),
            )
        return self.get(task_id)

    def complete(self, task_id: str, output: dict[str, Any]) -> HumanTaskRecord:
        now = time.time()
        with self._conn() as conn:
            conn.execute(
                "UPDATE human_tasks SET status='completed', output_json=?, completed_at=? WHERE id=?",
                (json.dumps(output), now, task_id),
            )
        return self.get(task_id)

    def get(self, task_id: str) -> HumanTaskRecord:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT id, activity_id, process_id, assignee_role, payload_json, status, "
                "claimed_by, output_json, enqueued_at, completed_at FROM human_tasks WHERE id=?",
                (task_id,),
            ).fetchone()
        if not row:
            raise KeyError(task_id)
        return HumanTaskRecord(
            id=row[0],
            activity_id=row[1],
            process_id=row[2],
            assignee_role=row[3],
            payload=json.loads(row[4]),
            status=row[5],
            claimed_by=row[6],
            output=json.loads(row[7]) if row[7] else {},
            enqueued_at=row[8],
            completed_at=row[9],
        )

    def list_pending(self, *, assignee_role: str | None = None) -> list[HumanTaskRecord]:
        sql = "SELECT id FROM human_tasks WHERE status='pending'"
        args: tuple = ()
        if assignee_role is not None:
            sql += " AND assignee_role=?"
            args = (assignee_role,)
        with self._conn() as conn:
            rows = conn.execute(sql, args).fetchall()
        return [self.get(rid) for (rid,) in rows]
