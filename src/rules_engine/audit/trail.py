"""AuditTrail: append-only event log, abstract interface + two implementations."""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterator, Protocol, runtime_checkable


@dataclass
class AuditEvent:
    """One auditable thing that happened in the platform."""

    event_type: str       # process.started, rule.fired, ai.called, hitl.completed, ...
    actor: str            # process_engine, rule:<name>, ai:<skill>, user:<id>
    process_id: str | None = None
    activity_id: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def to_json(self) -> str:
        return json.dumps(asdict(self), default=str, sort_keys=True)


@runtime_checkable
class AuditTrail(Protocol):
    def emit(self, event: AuditEvent) -> None: ...
    def events(self, *, process_id: str | None = None) -> list[AuditEvent]: ...


class MemoryAuditTrail:
    def __init__(self) -> None:
        self._events: list[AuditEvent] = []

    def emit(self, event: AuditEvent) -> None:
        self._events.append(event)

    def events(self, *, process_id: str | None = None) -> list[AuditEvent]:
        if process_id is None:
            return list(self._events)
        return [e for e in self._events if e.process_id == process_id]


_SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_events (
    event_id     TEXT PRIMARY KEY,
    event_type   TEXT NOT NULL,
    actor        TEXT NOT NULL,
    process_id   TEXT,
    activity_id  TEXT,
    payload_json TEXT NOT NULL,
    timestamp    REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS audit_events_process ON audit_events(process_id);
CREATE INDEX IF NOT EXISTS audit_events_type    ON audit_events(event_type);
"""


class SQLiteAuditTrail:
    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        with self._conn() as conn:
            conn.executescript(_SCHEMA)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def emit(self, event: AuditEvent) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO audit_events
                    (event_id, event_type, actor, process_id, activity_id, payload_json, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.event_type,
                    event.actor,
                    event.process_id,
                    event.activity_id,
                    json.dumps(event.payload, default=str),
                    event.timestamp,
                ),
            )

    def events(self, *, process_id: str | None = None) -> list[AuditEvent]:
        with self._conn() as conn:
            if process_id is None:
                rows = conn.execute(
                    "SELECT event_id, event_type, actor, process_id, activity_id, payload_json, timestamp "
                    "FROM audit_events ORDER BY timestamp"
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT event_id, event_type, actor, process_id, activity_id, payload_json, timestamp "
                    "FROM audit_events WHERE process_id=? ORDER BY timestamp",
                    (process_id,),
                ).fetchall()
        return [
            AuditEvent(
                event_id=r[0],
                event_type=r[1],
                actor=r[2],
                process_id=r[3],
                activity_id=r[4],
                payload=json.loads(r[5]),
                timestamp=r[6],
            )
            for r in rows
        ]
