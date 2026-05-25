import pytest

from rules_engine import dsl
from rules_engine.dsl import DSLError


def test_basic_comparisons():
    assert dsl("x > 5")({"x": 6}) is True
    assert dsl("x > 5")({"x": 5}) is False
    assert dsl("x == 'hi'")({"x": "hi"}) is True


def test_human_keywords():
    expr = dsl("tier == 'gold' AND total > 100")
    assert expr({"tier": "gold", "total": 250}) is True
    assert expr({"tier": "gold", "total": 50}) is False


def test_lowercase_keywords_also_work():
    assert dsl("a and b")({"a": True, "b": True}) is True
    assert dsl("a or b")({"a": False, "b": True}) is True
    assert dsl("not a")({"a": False}) is True


def test_symbolic_operators():
    assert dsl("a && b")({"a": True, "b": True}) is True
    assert dsl("a || b")({"a": False, "b": True}) is True
    assert dsl("!a")({"a": False}) is True


def test_in_and_not_in():
    assert dsl("country in ['US', 'CA']")({"country": "US"}) is True
    assert dsl("country in ['US', 'CA']")({"country": "MX"}) is False


def test_function_calls_allowed():
    assert dsl("len(items) > 2")({"items": [1, 2, 3]}) is True
    assert dsl("lower(name) == 'atul'")({"name": "ATUL"}) is True


def test_arithmetic():
    assert dsl("price * qty > 100")({"price": 30, "qty": 4}) is True


def test_unknown_fact_raises():
    with pytest.raises(DSLError):
        dsl("missing > 0")({"x": 1})


def test_disallowed_attribute_access():
    with pytest.raises(DSLError):
        dsl("x.startswith('a')")


def test_disallowed_call():
    with pytest.raises(DSLError):
        dsl("__import__('os').system('rm -rf /')")


def test_disallowed_node():
    # Lambda is not in the allowlist.
    with pytest.raises(DSLError):
        dsl("(lambda: 1)()")


def test_string_literal_preserves_keywords():
    # "AND" inside a string must not be translated.
    assert dsl("greeting == 'TRUE OR FALSE'")({"greeting": "TRUE OR FALSE"}) is True


def test_chained_comparison():
    assert dsl("0 < x < 10")({"x": 5}) is True
    assert dsl("0 < x < 10")({"x": 15}) is False
