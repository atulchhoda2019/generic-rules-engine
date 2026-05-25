from rules_engine import Engine, Facts
from rules_engine.registry import Registry


def test_plugin_function_basic():
    reg = Registry()

    @reg.rule(name="apply_tax", priority=10)
    def apply_tax(facts):
        if facts.get("country") == "US":
            facts["tax"] = facts["subtotal"] * 0.07

    engine = Engine(rules=reg.build_rules())
    facts, fired = engine.run(Facts({"country": "US", "subtotal": 100}))
    assert abs(facts["tax"] - 7.0) < 1e-9
    assert [r.name for r in fired] == ["apply_tax"]


def test_plugin_function_with_when_guard():
    reg = Registry()

    @reg.rule(name="vip", when=lambda f: f.get("tier") == "gold")
    def vip(facts):
        facts["discount"] = 0.2

    engine = Engine(rules=reg.build_rules())
    facts, fired = engine.run(Facts({"tier": "silver"}))
    assert "discount" not in facts
    assert fired == []

    facts, fired = engine.run(Facts({"tier": "gold"}))
    assert facts["discount"] == 0.2


def test_priority_ordering_across_styles():
    from rules_engine import Rule, dsl

    reg = Registry()

    @reg.rule(name="plugin_rule", priority=1)
    def plugin_rule(facts):
        facts["order"] = facts.get("order", []) + ["plugin"]

    dsl_rule = Rule(
        name="dsl_rule",
        when=dsl("True"),
        then=lambda f: f.update(order=f.get("order", []) + ["dsl"]),
        priority=10,
    )

    engine = Engine(rules=[dsl_rule, *reg.build_rules()])
    facts, _ = engine.run(Facts({}))
    assert facts["order"] == ["dsl", "plugin"]
