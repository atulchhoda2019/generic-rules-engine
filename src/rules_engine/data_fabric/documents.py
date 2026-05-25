"""Document records: files + extracted content + metadata.

Documents are first-class in the Data Fabric — the platform should
treat a PDF the same way it treats an invoice row.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Document:
    """A document with both raw bytes and (optionally) extracted text."""

    id: str
    filename: str
    mime_type: str
    raw_bytes: bytes
    extracted_text: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def size_bytes(self) -> int:
        return len(self.raw_bytes)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.raw_bytes).hexdigest()


class DocumentStore:
    """In-memory document store. For persistence, mirror the SQLite source pattern."""

    def __init__(self) -> None:
        self._docs: dict[str, Document] = {}

    def put(self, document: Document) -> Document:
        self._docs[document.id] = document
        return document

    def from_file(self, path: str | Path, *, doc_id: str | None = None,
                  mime_type: str = "application/octet-stream") -> Document:
        p = Path(path)
        raw = p.read_bytes()
        doc = Document(
            id=doc_id or p.name,
            filename=p.name,
            mime_type=mime_type,
            raw_bytes=raw,
        )
        return self.put(doc)

    def get(self, doc_id: str) -> Document | None:
        return self._docs.get(doc_id)

    def list(self) -> list[Document]:
        return list(self._docs.values())
