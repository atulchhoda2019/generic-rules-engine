import json

import pytest

from rules_engine import Engine, Facts
from rules_engine.loaders import load_json, load_yaml, rules_from_dicts


JSON_RULES = [
    {
        "name": "vip_discount",
        "when": "tier == 'gold' AND total > 100",
        "then": {"set": {"discount": 0.2}},
        "priority": 10,
    },
    {
        "name": "free_shipping",
        "when": "total > 50",
        "then": {"set": {"free_shipping": True}},
    },
]


def test_rules_from_dicts():
    rules = rules_from_dicts(JSON_RULES)
    engine = Engine(rules=rules)
    facts, fired = engine.run(Facts({"tier": "gold", "total": 250}))
    assert facts["discount"] == 0.2
    assert facts["free_shipping"] is True
    assert {r.name for r in fired} == {"vip_discount", "free_shipping"}


def test_load_json(tmp_path):
    p = tmp_path / "rules.json"
    p.write_text(json.dumps(JSON_RULES))
    rules = load_json(p)
    assert [r.name for r in rules] == ["vip_discount", "free_shipping"]


def test_load_yaml(tmp_path):
    pytest.importorskip("yaml")
    p = tmp_path / "rules.yaml"
    p.write_text(
        """
- name: vip_discount
  when: "tier == 'gold' AND total > 100"
  then:
    set:
      discount: 0.2
  priority: 10
"""
    )
    rules = load_yaml(p)
    assert rules[0].name == "vip_discount"
    facts, _ = Engine(rules=rules).run({"tier": "gold", "total": 200})
    assert facts["discount"] == 0.2


def test_invalid_rule_reports_name():
    with pytest.raises(ValueError, match="vip_discount"):
        rules_from_dicts([{"name": "vip_discount", "when": "x >", "then": {"set": {}}}])


def test_multiple_actions_in_one_rule():
    rules = rules_from_dicts([{
        "name": "combo",
        "when": "x > 0",
        "then": [
            {"set": {"a": 1}},
            {"set": {"b": 2}},
        ],
    }])
    facts, _ = Engine(rules=rules).run({"x": 5})
    assert facts["a"] == 1
    assert facts["b"] == 2
