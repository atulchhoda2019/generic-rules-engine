"""Load TOML files with one [[rules]] table per rule."""

from __future__ import annotations

import sys
from pathlib import Path

from rules_engine.engine import Rule
from rules_engine.loaders.json_yaml import rules_from_dicts

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib


def load_toml(path: str | Path) -> list[Rule]:
    with Path(path).open("rb") as stream:
        rules = tomllib.load(stream).get("rules")
    if not isinstance(rules, list) or not all(isinstance(item, dict) for item in rules):
        raise ValueError("Expected a TOML array of tables named 'rules' ([[rules]])")
    return rules_from_dicts(rules)
