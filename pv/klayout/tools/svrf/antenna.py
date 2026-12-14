"""Translate the Calibre antenna deck (NET AREA RATIO checks).

The antenna deck builds connectivity step by step: each CONNECT adds a layer
and the checks after it see only the layers connected so far. Every check
runs on a KLayout netter holding the CONNECT statements before it.

NET AREA RATIO a .. gate [ACCUMULATE [acc]] [ expr ] evaluates expr (or
area(a) / area(gate)) on the net of each gate shape, adds the value the
accumulation layer acc stored for that gate, and keeps the shapes of a on
nets where a gate meets the constraint.
"""

from __future__ import annotations

import re

from dataclasses import replace

from .deck import Deck, Rule
from .emit import Emitter
from .layers import LayerDefs
from .values import Untranslatable, bounds, rb, rb_str
from .parser import Node, Statement

_TOKEN_RE = re.compile(r"\s*(!!|AREA|PERIMETER|[A-Za-z_][\w.]*|\d+(?:\.\d*)?(?:[eE]-?\d+)?|[-+*/()\[\]])")


def ratio_expr(text: str, layers: list[str]) -> str:
    """SVRF [ AREA(L) / AREA(G) - ... ] -> Ruby over area (a) and perimeter
    (p) hashes keyed by layer name."""
    tokens = _TOKEN_RE.findall(text)
    if "".join(tokens) != re.sub(r"\s+", "", text):
        raise Untranslatable(f"ratio expression {text}")
    tokens = tokens[1:-1]  # drop [ ]
    out: list[str] = []
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t in ("AREA", "PERIMETER", "!!"):
            neg = t == "!!"
            if neg:
                i += 1
                t = tokens[i]
            if t not in ("AREA", "PERIMETER") or tokens[i + 1] != "(" or tokens[i + 3] != ")":
                raise Untranslatable(f"ratio term near {t}")
            name = tokens[i + 2]
            if name not in layers:
                raise Untranslatable(f"ratio layer {name} not among {layers}")
            term = f"{'a' if t == 'AREA' else 'p'}[{rb_str(name)}]"
            out.append(f"({term} != 0 ? 1.0 : 0.0)" if neg else term)
            i += 4
        elif re.fullmatch(r"\d+(?:\.\d*)?(?:[eE]-?\d+)?", t):
            out.append(repr(float(t)))
            i += 1
        elif t in "+-*/()":
            out.append(t)
            i += 1
        else:
            raise Untranslatable(f"ratio token {t}")
    return " ".join(out)


def with_ratio_exprs(rule: Rule) -> Rule:
    """The TVF deck writes a ratio expression as its own ``OUTLAYER [ .. ]``
    line; in SVRF it continues the NET AREA RATIO statement above it."""
    out: list[Statement] = []
    for st in rule.statements:
        prev = out[-1].expr if out else None
        if st.kind == "rdb_expr" and prev is not None and prev.kind == "NET AREA RATIO":
            if any(o.startswith("[") for o in prev.opts):
                raise Untranslatable("NET AREA RATIO with two ratio expressions")
            out[-1] = replace(out[-1], expr=replace(prev, opts=[*prev.opts, st.text.strip()]))
            continue
        out.append(st)
    return replace(rule, statements=out)


class AntennaEmitter(Emitter):
    def __init__(self, deck: Deck, layers: LayerDefs) -> None:
        super().__init__(deck, layers)
        self.gstep: dict[str, int] = {}
        self.stmt_step: list[int] = []
        k = 0
        for st in deck.statements:
            self.stmt_step.append(k)
            if st.kind == "assign":
                self.gstep[st.target] = k
            if st.kind == "directive" and st.text.split()[0] == "CONNECT":
                k += 1
        self.stmt_step.append(k)
        self.step = k
        self.target = ""
        self.max_step = 0

    def rule(self, rule: Rule) -> list[str]:
        self.step = self.stmt_step[rule.position]
        self.target = rule.name
        self.serial = 0
        return super().rule(with_ratio_exprs(rule))

    def global_ok(self, name: str) -> None:
        saved = (self.step, self.target)
        if name in self.gstep and name not in self.gcode:
            self.step, self.target = self.gstep[name], name
        try:
            super().global_ok(name)
        finally:
            self.step, self.target = saved

    def skip_statement(self, st: Statement) -> bool:
        if st.kind in ("rdb", "rdb_expr"):
            return True
        e = st.expr
        return st.kind == "output" and e is not None and e.kind == "NET AREA RATIO" and "PRINT" in e.opts

    def expr(self, n: Node) -> str:
        if n.kind == "NET" and len(n.operands) == 1 and n.operands[0].kind == "AREA":
            area = n.operands[0]
            if area.cons != [(">", 0.0)]:
                raise Untranslatable(f"NET AREA {area.cons}")
            return f"s_poly({self.expr(area.operands[0])})"
        if n.kind == "NET AREA RATIO":
            return self.ratio(n)
        return super().expr(n)

    def ratio(self, n: Node) -> str:
        names = []
        for op in n.operands:
            if op.kind != "layer":
                raise Untranslatable("NET AREA RATIO of a derived expression")
            names.append(op.name)
        acc = "nil"
        expr = "nil"
        opts = list(n.opts)
        i = 0
        while i < len(opts):
            if opts[i] == "ACCUMULATE":
                if i + 1 < len(opts) and not opts[i + 1].startswith("["):
                    self.ref(opts[i + 1])
                    acc = rb_str(opts[i + 1])
                    i += 1
            elif opts[i].startswith("["):
                expr = f"lambda {{ |a, p| {ratio_expr(opts[i], names)} }}"
            else:
                raise Untranslatable(f"NET AREA RATIO option {opts[i]}")
            i += 1
        if expr == "nil" and len(names) != 2:
            raise Untranslatable("NET AREA RATIO of several layers without an expression")
        for nm in self.step_layers(self.step):
            self.ref(nm)
        for nm in names:
            self.ref(nm)
        self.max_step = max(self.max_step, self.step)
        lo, hi = bounds(n.cons, 1e-9)
        self.serial = getattr(self, "serial", 0) + 1
        key = self.target if self.target in self.globals else f"{self.target}#{self.serial}"
        layer_list = ", ".join(rb_str(nm) for nm in names)
        return f"a_ratio({self.step}, {rb_str(key)}, [{layer_list}], {rb(lo)}, {rb(hi)}, {acc}, {expr})"

    def step_layers(self, step: int) -> list[str]:
        out: list[str] = []
        for names, by in self.layers.connects[:step]:
            out += names + ([by] if by else [])
        return out

    def connect_steps(self) -> list[str]:
        lines = ["SVRF_STEPS = ["]
        for names, by in self.layers.connects[: self.max_step]:
            pairs = [(nm, by) for nm in names] if by else [(names[0], nm) for nm in names[1:]]
            calls = "; ".join(f"n.connect(lay({rb_str(x)}), lay({rb_str(y)}))" for x, y in pairs)
            lines.append(f"  lambda {{ |n| {calls} }},")
        lines.append("]")
        return lines
