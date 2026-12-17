import pytest

from furniture_core.expr import ExpressionError, evaluate, resolve_parameters
from furniture_core.units import UnitError, format_inches, parse_length


@pytest.mark.parametrize(
    "text,mm",
    [("30in", 762.0), ('30"', 762.0), ("1 1/2in", 38.1), ("3/4in", 19.05), ("1-1/2in", 38.1), ("2ft", 609.6),
     ("12mm", 12.0), ("2.5cm", 25.0), ("18", 18.0), (18, 18.0), ("11.25in", 285.75), ("-1/2in", -12.7)],
)
def test_parse(text, mm):
    assert parse_length(text) == pytest.approx(mm)


@pytest.mark.parametrize("bad", ["", "abc", "1/0x", "in", "1..2in", None, True])
def test_parse_rejects(bad):
    with pytest.raises(UnitError):
        parse_length(bad)


def test_round_trip_to_32nd_inch():
    for n in range(0, 32 * 120):
        mm = n * 25.4 / 32
        text = format_inches(mm)
        assert parse_length(text) == pytest.approx(mm, abs=1e-9), text


@pytest.mark.parametrize(
    "mm,text",
    [(762.0, '30"'), (38.1, '1 1/2"'), (19.05, '3/4"'), (0, '0"'), (-12.7, '-1/2"'), (285.75, '11 1/4"')],
)
def test_format(mm, text):
    assert format_inches(mm) == text


def test_format_rounds_to_nearest_32nd():
    assert format_inches(25.4 * (1 / 64 + 0.001)) == '1/32"'


def test_expressions():
    env = {"width": 762.0, "ply": 18.0}
    assert evaluate("width - 2*ply", env) == 726.0
    assert evaluate("width - 3/4in", env) == pytest.approx(762 - 19.05)
    assert evaluate("1 1/2in + 1", env) == pytest.approx(39.1)
    assert evaluate("max(ply, 20) + ceil(0.2)", env) == 21.0
    assert evaluate(5, env) == 5.0
    assert evaluate("-ply", env) == -18.0


@pytest.mark.parametrize("bad", ["nope + 1", "1 +", "2 ** 3", "__import__('os')", "ply.real", "1/0", True, None])
def test_expressions_reject(bad):
    with pytest.raises(ExpressionError):
        evaluate(bad, {"ply": 18.0})


def test_parameters_resolve_in_any_order_and_detect_cycles():
    assert resolve_parameters({"b": "a * 2", "a": "3in"}) == {"a": pytest.approx(76.2), "b": pytest.approx(152.4)}
    with pytest.raises(ExpressionError):
        resolve_parameters({"a": "b", "b": "a"})
