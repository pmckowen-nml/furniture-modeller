"""Parameter expressions: arithmetic over named parameters, with unit literals (`3/4in`)."""
from __future__ import annotations

import ast
import math
import operator
import re

from .units import UNIT_MM


class ExpressionError(ValueError):
    pass


class UnknownName(ExpressionError):
    pass


_UNIT_LITERAL = re.compile(
    r"(?<![\w.])(?:(\d+)[ ]+(\d+)/(\d+)|(\d+)/(\d+)|(\d+(?:\.\d+)?|\.\d+))\s*(mm|cm|in|ft|m)(?![\w.])"
)

_FUNCS = {"min": min, "max": max, "ceil": math.ceil, "floor": math.floor, "round": round, "abs": abs}
_BINOPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def _substitute_units(match: re.Match) -> str:
    if match.group(1) is not None:
        value = int(match.group(1)) + int(match.group(2)) / int(match.group(3))
    elif match.group(4) is not None:
        value = int(match.group(4)) / int(match.group(5))
    else:
        value = float(match.group(6))
    return f"({value * UNIT_MM[match.group(7)]!r})"


def _eval(node, env):
    if isinstance(node, ast.Expression):
        return _eval(node.body, env)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.Name):
        if node.id not in env:
            raise UnknownName(f"unknown name {node.id!r}")
        return env[node.id]
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        return _BINOPS[type(node.op)](_eval(node.left, env), _eval(node.right, env))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        value = _eval(node.operand, env)
        return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS and not node.keywords:
        return float(_FUNCS[node.func.id](*[_eval(a, env) for a in node.args]))
    raise ExpressionError(f"unsupported syntax: {ast.dump(node)[:60]}")


def evaluate(expr, env: dict) -> float:
    """Evaluate a number or an expression string against `env` (name -> float)."""
    if isinstance(expr, bool):
        raise ExpressionError(f"not a number or expression: {expr!r}")
    if isinstance(expr, (int, float)):
        return float(expr)
    if not isinstance(expr, str):
        raise ExpressionError(f"not a number or expression: {expr!r}")
    text = _UNIT_LITERAL.sub(_substitute_units, expr.strip())
    try:
        tree = ast.parse(text, mode="eval")
        value = _eval(tree, env)
    except ZeroDivisionError:
        raise ExpressionError(f"division by zero in {expr!r}") from None
    except SyntaxError:
        raise ExpressionError(f"cannot parse expression {expr!r}") from None
    except UnknownName as e:
        raise UnknownName(f"{e} in {expr!r}") from None
    if not math.isfinite(value):
        raise ExpressionError(f"non-finite result for {expr!r}")
    return float(value)


def resolve_parameters(raw: dict) -> dict:
    """Resolve named parameters that may refer to each other, in any order."""
    env: dict = {}
    pending = dict(raw)
    while pending:
        progressed = False
        for name in list(pending):
            try:
                env[name] = evaluate(pending[name], env)
            except UnknownName:
                continue
            del pending[name]
            progressed = True
        if not progressed:
            raise ExpressionError(f"unresolved parameters (unknown name or cycle): {sorted(pending)}")
    return env


def to_int(value: float, what: str) -> int:
    if abs(value - round(value)) > 1e-9:
        raise ExpressionError(f"{what} must be a whole number, got {value}")
    return int(round(value))
