"""Loaders translate external rule formats into `Rule` objects."""

from rules_engine.loaders.decision_table import load_decision_table
from rules_engine.loaders.json_yaml import load_json, load_yaml, rules_from_dicts
from rules_engine.loaders.toml import load_toml

__all__ = ["load_decision_table", "load_json", "load_toml", "load_yaml", "rules_from_dicts"]
