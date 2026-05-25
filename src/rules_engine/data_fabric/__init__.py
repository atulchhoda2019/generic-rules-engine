"""Data Fabric: a unified, no-copy context layer over heterogeneous sources.

Mirrors the role of Appian's Data Fabric: define `RecordType` once,
adapt to any underlying source (memory, SQLite, REST, files), and let
the rest of the platform query records and documents through one
interface.
"""

from rules_engine.data_fabric.documents import Document, DocumentStore
from rules_engine.data_fabric.query import Query
from rules_engine.data_fabric.record import FieldSpec, Record, RecordType
from rules_engine.data_fabric.sources.memory import MemorySource
from rules_engine.data_fabric.sources.sqlite import SQLiteSource

__all__ = [
    "Document",
    "DocumentStore",
    "FieldSpec",
    "MemorySource",
    "Query",
    "Record",
    "RecordType",
    "SQLiteSource",
]
