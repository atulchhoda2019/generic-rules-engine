import pytest

from rules_engine.data_fabric import (
    FieldSpec,
    MemorySource,
    Query,
    RecordType,
    SQLiteSource,
)


def make_rt(source):
    return RecordType(
        name="Invoice",
        fields=[
            FieldSpec("vendor", str, required=True),
            FieldSpec("amount", float),
            FieldSpec("approved", bool, default=False),
        ],
        source=source,
    )


def test_memory_crud_roundtrip():
    rt = make_rt(MemorySource())
    rt.upsert("inv-1", vendor="Acme", amount=100.0, approved=True)
    r = rt.get("inv-1")
    assert r is not None and r["vendor"] == "Acme"
    rt.upsert("inv-1", vendor="Acme", amount=150.0, approved=True)
    assert rt.get("inv-1")["amount"] == 150.0
    assert rt.delete("inv-1") is True
    assert rt.get("inv-1") is None


def test_query_filter_order_limit():
    rt = make_rt(MemorySource())
    rt.upsert("a", vendor="Acme", amount=100.0)
    rt.upsert("b", vendor="Beta", amount=50.0)
    rt.upsert("c", vendor="Gamma", amount=200.0)

    results = rt.list(Query().gt("amount", 75).order_by("amount", descending=True))
    assert [r.id for r in results] == ["c", "a"]

    assert [r.id for r in rt.list(Query().eq("vendor", "Beta"))] == ["b"]
    assert len(rt.list(Query().limit(2))) == 2


def test_validation_rejects_wrong_type():
    rt = make_rt(MemorySource())
    with pytest.raises(TypeError):
        rt.upsert("x", vendor="Acme", amount="not a float")
    with pytest.raises(ValueError):
        rt.upsert("x", amount=100.0)  # missing required
    with pytest.raises(ValueError):
        rt.upsert("x", vendor="Acme", amount=100.0, unknown="?")


def test_sqlite_source_persists(tmp_path):
    db = tmp_path / "fabric.db"
    rt1 = make_rt(SQLiteSource(db, "Invoice"))
    rt1.upsert("inv-1", vendor="Acme", amount=100.0, approved=True)

    # Re-open the source — data survives.
    rt2 = make_rt(SQLiteSource(db, "Invoice"))
    assert rt2.get("inv-1") is not None
    assert rt2.get("inv-1")["amount"] == 100.0


def test_find_one_returns_first_match():
    rt = make_rt(MemorySource())
    rt.upsert("a", vendor="Acme", amount=10.0)
    rt.upsert("b", vendor="Acme", amount=20.0)
    r = rt.find_one(Query().eq("vendor", "Acme"))
    assert r is not None and r.id in {"a", "b"}
