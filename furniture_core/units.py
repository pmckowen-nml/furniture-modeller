"""Units: millimetres are stored; inches and fractions are typed and shown."""
from __future__ import annotations

import math
import re

MM_PER_IN = 25.4

UNIT_MM = {"mm": 1.0, "cm": 10.0, "m": 1000.0, "in": MM_PER_IN, '"': MM_PER_IN, "ft": 12 * MM_PER_IN, "'": 12 * MM_PER_IN}

_LENGTH_RE = re.compile(
    r"""^\s*(?P<sign>-)?\s*
    (?:(?P<whole>\d+)[\s-]+(?P<num>\d+)/(?P<den>\d+)
      |(?P<fnum>\d+)/(?P<fden>\d+)
      |(?P<dec>\d+(?:\.\d+)?|\.\d+))
    \s*(?P<unit>mm|cm|m|in|ft|"|')?\s*$""",
    re.VERBOSE,
)


class UnitError(ValueError):
    pass


def parse_length(value) -> float:
    """Parse a length to millimetres. Numbers are millimetres; strings may carry a unit
    (`30in`, `1 1/2in`, `3/4"`, `2ft`, `12mm`); a bare numeric string is millimetres."""
    if isinstance(value, bool):
        raise UnitError(f"not a length: {value!r}")
    if isinstance(value, (int, float)):
        return float(value)
    if not isinstance(value, str):
        raise UnitError(f"not a length: {value!r}")
    m = _LENGTH_RE.match(value)
    if not m:
        raise UnitError(f"cannot parse length: {value!r}")
    if m.group("whole") is not None:
        number = int(m.group("whole")) + int(m.group("num")) / int(m.group("den"))
    elif m.group("fnum") is not None:
        number = int(m.group("fnum")) / int(m.group("fden"))
    else:
        number = float(m.group("dec"))
    if m.group("sign"):
        number = -number
    return number * UNIT_MM[m.group("unit") or "mm"]


def format_inches(mm: float, denominator: int = 32) -> str:
    """Format millimetres as inches and a reduced fraction, to the nearest 1/denominator in."""
    steps = round(mm / MM_PER_IN * denominator)
    sign = "-" if steps < 0 else ""
    steps = abs(steps)
    whole, rem = divmod(steps, denominator)
    if rem == 0:
        return f'{sign}{whole}"'
    g = math.gcd(rem, denominator)
    frac = f"{rem // g}/{denominator // g}"
    return f'{sign}{whole} {frac}"' if whole else f'{sign}{frac}"'
