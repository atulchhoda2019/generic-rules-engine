from rules_engine import Engine, ExecutionMode, Facts, Rule


def test_first_match_stops_after_one():
    fired_names = []
    engine = Engine(mode=ExecutionMode.FIRST_MATCH)
    engine.add(Rule("a", lambda f: True, lambda f: fired_names.append("a"), priority=1))
    engine.add(Rule("b", lambda f: True, lambda f: fired_names.append("b"), priority=10))
    engine.run({})
    assert fired_names == ["b"]  # priority wins


def test_all_match_fires_in_priority_order():
    fired_names = []
    engine = Engine(mode=ExecutionMode.ALL_MATCH)
    engine.add(Rule("low", lambda f: True, lambda f: fired_names.append("low"), priority=1))
    engine.add(Rule("hi", lambda f: True, lambda f: fired_names.append("hi"), priority=10))
    engine.add(Rule("never", lambda f: False, lambda f: fired_names.append("never")))
    engine.run({})
    assert fired_names == ["hi", "low"]


def test_until_stable_chains():
    engine = Engine(mode=ExecutionMode.UNTIL_STABLE)
    engine.add(Rule(
        "promote_to_silver",
        when=lambda f: f.get("points", 0) >= 100 and f.get("tier") is None,
        then=lambda f: f.update(tier="silver"),
    ))
    engine.add(Rule(
        "promote_to_gold",
        when=lambda f: f.get("tier") == "silver" and f.get("points", 0) >= 500,
        then=lambda f: f.update(tier="gold"),
    ))
    facts, fired = engine.run({"points": 600})
    assert facts["tier"] == "gold"
    assert [r.name for r in fired] == ["promote_to_silver", "promote_to_gold"]


def test_facts_dirty_tracking():
    f = Facts({"x": 1})
    f["x"] = 1  # no-op
    assert f.dirty_keys() == frozenset()
    f["x"] = 2
    assert f.dirty_keys() == frozenset({"x"})
    f.clear_dirty()
    assert f.dirty_keys() == frozenset()


def test_priority_tie_broken_by_insertion_order():
    order = []
    engine = Engine()
    engine.add(Rule("a", lambda f: True, lambda f: order.append("a")))
    engine.add(Rule("b", lambda f: True, lambda f: order.append("b")))
    engine.run({})
    assert order == ["a", "b"]
