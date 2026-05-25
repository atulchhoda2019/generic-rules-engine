from rules_engine import Engine, ExecutionMode, Facts
from rules_engine.loaders.decision_table import load_decision_table, rules_from_table


TABLE = [
    ["name",          "when:country", "when:total", "set:shipping", "set:tax_rate", "priority"],
    ["us_high",       "US",           "> 100",      "free",         "0.07",         "10"],
    ["us_low",        "US",           "<= 100",     "standard",     "0.07",         "5"],
    ["eu_any",        "in [DE, FR]",  "*",          "standard",     "0.20",         "1"],
    ["fallback",      "*",            "*",          "standard",     "0.0",          "0"],
]


def test_decision_table_first_match():
    rules = rules_from_table(TABLE)
    engine = Engine(rules=rules, mode=ExecutionMode.FIRST_MATCH)
    facts, fired = engine.run(Facts({"country": "US", "total": 150}))
    assert facts["shipping"] == "free"
    assert facts["tax_rate"] == 0.07
    assert [r.name for r in fired] == ["us_high"]


def test_decision_table_eu():
    rules = rules_from_table(TABLE)
    engine = Engine(rules=rules, mode=ExecutionMode.FIRST_MATCH)
    facts, _ = engine.run(Facts({"country": "DE", "total": 200}))
    assert facts["tax_rate"] == 0.20


def test_decision_table_fallback():
    rules = rules_from_table(TABLE)
    engine = Engine(rules=rules, mode=ExecutionMode.FIRST_MATCH)
    facts, fired = engine.run(Facts({"country": "JP", "total": 10}))
    assert [r.name for r in fired] == ["fallback"]
    assert facts["shipping"] == "standard"


def test_load_decision_table_from_csv(tmp_path):
    import csv
    p = tmp_path / "rules.csv"
    with p.open("w", newline="") as f:
        csv.writer(f).writerows(TABLE)
    rules = load_decision_table(p)
    assert [r.name for r in rules] == ["us_high", "us_low", "eu_any", "fallback"]
