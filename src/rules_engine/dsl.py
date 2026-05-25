"""Safe DSL expression parser and evaluator.

Supports a small expression language with the same lexical shape as
Python expressions, but evaluated against a strict allowlist so that no
attribute access, no calls (except whitelisted), and no imports are
possible.

Grammar (informal):
    expr        := or_expr
    or_expr     := and_expr (("OR" | "or" | "||") and_expr)*
    and_expr    := not_expr (("AND" | "and" | "&&") not_expr)*
    not_expr    := ("NOT" | "not" | "!") not_expr | comparison
    comparison  := arith (cmp_op arith)*
    cmp_op      := == != < <= > >= in not_in
    arith       := term (("+" | "-") term)*
    term        := factor (("*" | "/" | "%") factor)*
    factor      := ("-" | "+") factor | atom
    atom        := number | string | bool | null | name | "(" expr ")"
                 | "[" (expr ("," expr)*)? "]"
                 | call
    call        := name "(" (expr ("," expr)*)? ")"   # only whitelisted names

Whitelisted call names: len, abs, min, max, round, lower, upper, contains,
startswith, endswith, int, float, str, bool, in.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Any, Callable, Mapping


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DSLExpression:
    """Compiled DSL expression. Callable: `expr(facts) -> bool`."""

    source: str
    _tree: ast.AST

    def __call__(self, facts: Mapping[str, Any]) -> Any:
        return _eval(self._tree, facts)

    def __repr__(self) -> str:
        return f"DSLExpression({self.source!r})"


def dsl(source: str) -> DSLExpression:
    """Compile a DSL expression string.

    Raises DSLError if the expression uses disallowed syntax.
    """
    normalized = _normalize(source).strip()
    try:
        tree = ast.parse(normalized, mode="eval")
    except SyntaxError as e:
        raise DSLError(f"Invalid DSL expression: {source!r} ({e.msg})") from e
    _validate(tree.body)
    return DSLExpression(source=source, _tree=tree.body)


class DSLError(ValueError):
    """Raised when a DSL expression is invalid or uses disallowed syntax."""


# ---------------------------------------------------------------------------
# Normalization: translate human-friendly keywords to Python equivalents.
# ---------------------------------------------------------------------------


def _normalize(source: str) -> str:
    """Translate human-friendly tokens (AND, OR, NOT, &&, ||, !) to Python.

    We tokenize loosely to avoid mangling identifiers like `band` or
    string literals containing those words.
    """
    out: list[str] = []
    i = 0
    n = len(source)
    while i < n:
        ch = source[i]
        # String literal: copy through unchanged
        if ch in ("'", '"'):
            quote = ch
            j = i + 1
            while j < n:
                if source[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if source[j] == quote:
                    j += 1
                    break
                j += 1
            out.append(source[i:j])
            i = j
            continue
        # Identifier or keyword
        if ch.isalpha() or ch == "_":
            j = i
            while j < n and (source[j].isalnum() or source[j] == "_"):
                j += 1
            word = source[i:j]
            upper = word.upper()
            if upper == "AND":
                out.append("and")
            elif upper == "OR":
                out.append("or")
            elif upper == "NOT":
                out.append("not")
            elif upper == "TRUE":
                out.append("True")
            elif upper == "FALSE":
                out.append("False")
            elif upper == "NULL" or upper == "NONE":
                out.append("None")
            else:
                out.append(word)
            i = j
            continue
        # Operator translations
        if ch == "&" and i + 1 < n and source[i + 1] == "&":
            out.append(" and ")
            i += 2
            continue
        if ch == "|" and i + 1 < n and source[i + 1] == "|":
            out.append(" or ")
            i += 2
            continue
        if ch == "!" and (i + 1 >= n or source[i + 1] != "="):
            out.append(" not ")
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


# ---------------------------------------------------------------------------
# Validation: walk the AST and reject anything not on the allowlist.
# ---------------------------------------------------------------------------


_ALLOWED_NODES: tuple[type, ...] = (
    ast.Expression,
    ast.BoolOp, ast.And, ast.Or,
    ast.UnaryOp, ast.Not, ast.USub, ast.UAdd,
    ast.BinOp, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Mod, ast.FloorDiv,
    ast.Compare, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.In, ast.NotIn,
    ast.Constant, ast.Name, ast.Load,
    ast.Call, ast.List, ast.Tuple,
    ast.Subscript, ast.Index, ast.Slice,
)


_ALLOWED_CALLS: frozenset[str] = frozenset({
    "len", "abs", "min", "max", "round",
    "lower", "upper", "contains", "startswith", "endswith",
    "int", "float", "str", "bool",
})


def _validate(node: ast.AST) -> None:
    for child in ast.walk(node):
        if not isinstance(child, _ALLOWED_NODES):
            raise DSLError(f"Disallowed syntax: {type(child).__name__}")
        if isinstance(child, ast.Call):
            if not isinstance(child.func, ast.Name):
                raise DSLError("Only direct function calls are allowed")
            if child.func.id not in _ALLOWED_CALLS:
                raise DSLError(f"Disallowed function: {child.func.id}")


# ---------------------------------------------------------------------------
# Evaluation: walk the AST against a Facts mapping.
# ---------------------------------------------------------------------------


def _call_lower(x: str) -> str:
    return x.lower()


def _call_upper(x: str) -> str:
    return x.upper()


def _call_contains(haystack: Any, needle: Any) -> bool:
    return needle in haystack


def _call_startswith(s: str, prefix: str) -> bool:
    return s.startswith(prefix)


def _call_endswith(s: str, suffix: str) -> bool:
    return s.endswith(suffix)


_CALL_TABLE: dict[str, Callable[..., Any]] = {
    "len": len, "abs": abs, "min": min, "max": max, "round": round,
    "int": int, "float": float, "str": str, "bool": bool,
    "lower": _call_lower, "upper": _call_upper,
    "contains": _call_contains,
    "startswith": _call_startswith, "endswith": _call_endswith,
}


def _eval(node: ast.AST, facts: Mapping[str, Any]) -> Any:
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id not in facts:
            raise DSLError(f"Unknown fact: {node.id!r}")
        return facts[node.id]
    if isinstance(node, ast.BoolOp):
        if isinstance(node.op, ast.And):
            result = True
            for v in node.values:
                result = _eval(v, facts)
                if not result:
                    return result
            return result
        if isinstance(node.op, ast.Or):
            result = False
            for v in node.values:
                result = _eval(v, facts)
                if result:
                    return result
            return result
    if isinstance(node, ast.UnaryOp):
        operand = _eval(node.operand, facts)
        if isinstance(node.op, ast.Not):
            return not operand
        if isinstance(node.op, ast.USub):
            return -operand
        if isinstance(node.op, ast.UAdd):
            return +operand
    if isinstance(node, ast.BinOp):
        left = _eval(node.left, facts)
        right = _eval(node.right, facts)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            return left / right
        if isinstance(node.op, ast.FloorDiv):
            return left // right
        if isinstance(node.op, ast.Mod):
            return left % right
    if isinstance(node, ast.Compare):
        left = _eval(node.left, facts)
        for op, comparator in zip(node.ops, node.comparators):
            right = _eval(comparator, facts)
            if not _cmp(left, op, right):
                return False
            left = right
        return True
    if isinstance(node, ast.List) or isinstance(node, ast.Tuple):
        return [_eval(e, facts) for e in node.elts]
    if isinstance(node, ast.Call):
        # _validate has already ensured node.func is a Name in the allowlist.
        assert isinstance(node.func, ast.Name)
        fn = _CALL_TABLE[node.func.id]
        args = [_eval(a, facts) for a in node.args]
        return fn(*args)
    if isinstance(node, ast.Subscript):
        value = _eval(node.value, facts)
        # ast.Index was removed in 3.9+; on newer versions slice is the expression itself.
        slice_node = node.slice.value if isinstance(node.slice, ast.Index) else node.slice  # type: ignore[attr-defined]
        return value[_eval(slice_node, facts)]
    raise DSLError(f"Unsupported node: {type(node).__name__}")


def _cmp(left: Any, op: ast.cmpop, right: Any) -> bool:
    if isinstance(op, ast.Eq):
        return bool(left == right)
    if isinstance(op, ast.NotEq):
        return bool(left != right)
    if isinstance(op, ast.Lt):
        return bool(left < right)
    if isinstance(op, ast.LtE):
        return bool(left <= right)
    if isinstance(op, ast.Gt):
        return bool(left > right)
    if isinstance(op, ast.GtE):
        return bool(left >= right)
    if isinstance(op, ast.In):
        return left in right
    if isinstance(op, ast.NotIn):
        return left not in right
    raise DSLError(f"Unsupported comparator: {type(op).__name__}")
