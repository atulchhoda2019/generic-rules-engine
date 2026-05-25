from rules_engine.audit import AuditEvent, MemoryAuditTrail, SQLiteAuditTrail


def test_memory_trail_filters_by_process():
    t = MemoryAuditTrail()
    t.emit(AuditEvent(event_type="x", actor="a", process_id="p1"))
    t.emit(AuditEvent(event_type="y", actor="a", process_id="p2"))
    t.emit(AuditEvent(event_type="z", actor="a", process_id="p1"))
    assert {e.event_type for e in t.events(process_id="p1")} == {"x", "z"}
    assert len(t.events()) == 3


def test_sqlite_trail_persists(tmp_path):
    db = tmp_path / "audit.db"
    t1 = SQLiteAuditTrail(db)
    t1.emit(AuditEvent(event_type="started", actor="engine",
                       process_id="p1", payload={"foo": 1}))
    t2 = SQLiteAuditTrail(db)
    events = t2.events(process_id="p1")
    assert len(events) == 1
    assert events[0].payload == {"foo": 1}
