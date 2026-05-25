"""Facts: a dict-like fact container with change tracking.

`Facts` is what gets passed to each rule's `when` and `then`. It behaves
like a regular dict, but records keys that were mutated during a rule's
`then` block so the engine can decide whether to re-evaluate.
"""

from __future__ import annotations

from typing import Any, Iterator, Mapping


class Facts:
    def __init__(self, initial: Mapping[str, Any] | None = None) -> None:
        self._data: dict[str, Any] = dict(initial or {})
        self._dirty: set[str] = set()

    # --- mutation ------------------------------------------------------
    def __setitem__(self, key: str, value: Any) -> None:
        if key not in self._data or self._data[key] != value:
            self._dirty.add(key)
        self._data[key] = value

    def update(self, *args: Mapping[str, Any], **kwargs: Any) -> None:
        for src in (*args, kwargs):
            for k, v in src.items():
                self[k] = v

    # --- reads ---------------------------------------------------------
    def __getitem__(self, key: str) -> Any:
        return self._data[key]

    def __contains__(self, key: object) -> bool:
        return key in self._data

    def __iter__(self) -> Iterator[str]:
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def as_dict(self) -> dict[str, Any]:
        return dict(self._data)

    # --- dirty tracking ------------------------------------------------
    def dirty_keys(self) -> frozenset[str]:
        return frozenset(self._dirty)

    def clear_dirty(self) -> None:
        self._dirty.clear()

    def __repr__(self) -> str:
        return f"Facts({self._data!r})"
