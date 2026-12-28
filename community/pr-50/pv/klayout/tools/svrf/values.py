"""SVRF constraint values and their Ruby spelling in the generated decks."""

from __future__ import annotations

import re

LEN_EPS = 0.001  # 1 dbu
AREA_EPS = 1e-6  # 1 dbu^2
ANGLE_EPS = 1e-6
_CONS_RE = re.compile(r"^(<=|>=|==|!=|<|>)(-?[\d.]+(?:e-?\d+)?)$")


class Untranslatable(Exception):
    """The rule needs a construct the translation does not support."""


def bounds(cons: list[tuple[str, float]], eps: float) -> tuple[float | None, float | None]:
    """SVRF constraints -> [lo, hi): lo inclusive, hi exclusive."""
    lo: float | None = None
    hi: float | None = None
    for op, v in cons:
        if op == "<":
            hi = v
        elif op == "<=":
            hi = v + eps
        elif op == ">":
            lo = v + eps
        elif op == ">=":
            lo = v
        elif op == "==":
            lo, hi = v, v + eps
        else:
            raise Untranslatable(f"constraint {op} {v}")
    return lo, hi


def opt_cons(opts: list[str], i: int) -> tuple[list[tuple[str, float]], int]:
    """Constraint tokens ("<0.15") from opts[i:], and the index after them."""
    cons = []
    while i < len(opts) and (m := _CONS_RE.match(opts[i])):
        cons.append((m.group(1), float(m.group(2))))
        i += 1
    return cons, i


def rb(v: float | None) -> str:
    return "nil" if v is None else repr(round(v, 9))


def rb_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("#", "\\#") + '"'


def rb_bool(v: bool) -> str:
    return "true" if v else "false"
