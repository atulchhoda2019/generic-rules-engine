import json
from datetime import date, datetime, time, timezone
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



def test_toml_dates_are_native_in_engine_and_iso_in_cli(tmp_path, capsys):
    rules = tmp_path / "calendar.toml"
    rules.write_text(
        '[[rules]]\nname = "ship"\nwhen = "total > 0"\n'
        'then.set.ship_date = 2026-12-30\n'
        'then.set.schedule = { times = [09:15:00, 2026-12-30T12:00:00Z] }\n'
    )
    facts = tmp_path / "facts.json"
    facts.write_text('{"total": 1}')
    result, _ = Engine(rules=load_toml(rules)).run({"total": 1})
    assert result["ship_date"] == date(2026, 12, 30)
    assert result["schedule"]["times"] == [
        time(9, 15),
        datetime(2026, 12, 30, 12, tzinfo=timezone.utc),
    ]

    assert main(["run", "--rules", str(rules), "--facts", str(facts)]) == 0
    data = json.loads(capsys.readouterr().out)["facts"]
    assert data["ship_date"] == "2026-12-30"
    assert data["schedule"]["times"] == ["09:15:00", "2026-12-30T12:00:00+00:00"]


@pytest.mark.parametrize("value", ["nan", "inf", "-inf"])
def test_toml_cli_rejects_nonfinite_output(tmp_path, capsys, value):
    rules = tmp_path / "limits.toml"
    rules.write_text(
        '[[rules]]\nname = "limits"\nwhen = "total > 0"\n'
        f'then.set.thresholds = [0.5, {value}]\n'
    )
    facts = tmp_path / "facts.json"
    facts.write_text('{"total": 1}')

    assert main(["run", "--rules", str(rules), "--facts", str(facts)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "non-finite" in captured.err
