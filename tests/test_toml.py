import json
from pathlib import Path

import pytest

from rules_engine import Engine
from rules_engine.cli import main
from rules_engine.loaders import load_toml

RULES = Path(__file__).with_name("fixtures") / "rules.toml"


def test_load_toml():
    rules = load_toml(RULES)
    assert [r.name for r in rules] == ["vip_discount", "free_shipping"]
    assert rules[0].priority == 10
    facts, _ = Engine(rules=rules).run({"tier": "gold", "total": 250})
    assert facts["discount"] == 0.2
    assert facts["free_shipping"] is True


def test_toml_cli(tmp_path, capsys):
    facts = tmp_path / "facts.json"
    facts.write_text(json.dumps({"tier": "silver", "total": 75}))
    assert main(["run", "--rules", str(RULES), "--facts", str(facts)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert [rule["name"] for rule in result["fired"]] == ["free_shipping"]


@pytest.mark.parametrize("data", ["", "[rules]", 'rules = ["not a table"]'])
def test_invalid_toml_structure(tmp_path, data):
    path = tmp_path / "invalid.toml"
    path.write_text(data)
    with pytest.raises(ValueError, match="rules"):
        load_toml(path)


def test_reports_invalid_rule_name(tmp_path):
    path = tmp_path / "invalid.toml"
    path.write_text('[[rules]]\nname = "missing_condition"')
    with pytest.raises(ValueError, match="missing_condition"):
        load_toml(path)
