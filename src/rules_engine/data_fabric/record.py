"""RecordType, Record, and the abstract Source contract.

`RecordType` is a schema (name + field specs). `Record` is one row.
Concrete sources (memory, SQLite, REST, ...) implement `Source`; the
record type stays oblivious to where rows actually live.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Iterator, Mapping, Protocol, runtime_checkable

from rules_engine.data_fabric.query import Query


PRIMITIVE_TYPES: tuple[type, ...] = (str, int, float, bool, bytes, type(None))


@dataclass(frozen=True)
class FieldSpec:
    """One column of a record type."""

    name: str
    type: type = str
    required: bool = False
    default: Any = None


@dataclass
class Record:
    """One row of a RecordType."""

    record_type: str
    id: str
    fields: dict[str, Any] = field(default_factory=dict)

    def __getitem__(self, key: str) -> Any:
        return self.fields[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.fields[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        return self.fields.get(key, default)

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.id, "type": self.record_type, **self.fields}


@runtime_checkable
class Source(Protocol):
    """Anything that can store/retrieve records of a single type."""

    def get(self, record_id: str) -> Record | None: ...
    def list(self, query: Query | None = None) -> Iterable[Record]: ...
    def upsert(self, record: Record) -> Record: ...
    def delete(self, record_id: str) -> bool: ...


class RecordType:
    """Schema + binding to a Source."""

    def __init__(
        self,
        name: str,
        fields: Iterable[FieldSpec],
        source: Source,
    ) -> None:
        self.name = name
        self.fields: dict[str, FieldSpec] = {f.name: f for f in fields}
        self.source = source

    # --- CRUD ---------------------------------------------------------
    def get(self, record_id: str) -> Record | None:
        return self.source.get(record_id)

    def list(self, query: Query | None = None) -> list[Record]:
        return list(self.source.list(query))

    def upsert(self, record_id: str, **fields: Any) -> Record:
        self._validate(fields)
        record = Record(record_type=self.name, id=record_id, fields=dict(fields))
        return self.source.upsert(record)

    def delete(self, record_id: str) -> bool:
        return self.source.delete(record_id)

    def find_one(self, query: Query) -> Record | None:
        for r in self.source.list(query):
            return r
        return None

    # --- iteration ----------------------------------------------------
    def __iter__(self) -> Iterator[Record]:
        return iter(self.source.list())

    # --- validation ---------------------------------------------------
    def _validate(self, fields: Mapping[str, Any]) -> None:
        for name, spec in self.fields.items():
            if name not in fields:
                if spec.required and spec.default is None:
                    raise ValueError(f"{self.name}: missing required field {name!r}")
                continue
            value = fields[name]
            if value is None:
                continue
            if not isinstance(value, spec.type):
                raise TypeError(
                    f"{self.name}.{name}: expected {spec.type.__name__}, "
                    f"got {type(value).__name__}"
                )
        unknown = set(fields) - set(self.fields)
        if unknown:
            raise ValueError(f"{self.name}: unknown fields {sorted(unknown)}")

    def __repr__(self) -> str:
        return f"RecordType({self.name!r}, fields={list(self.fields)})"
