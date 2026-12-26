"""Translate a parsed SVRF deck into KLayout DRC decks.

Every SVRF layer operation maps to one helper in prelude.rb. Rule and layer
names are the Calibre ones. Global derived layers are emitted as memoized
blocks, so a run computes only the layers its selected rules need. CONNECT
statements become one KLayout netter per connected group of layers; derived
layers used in net-aware operations take the nets of the connected layer they
derive from.

A rule the translation cannot express raises Untranslatable; ``generate``
reports it with the reason instead of dropping it silently.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .deck import Deck, Rule
from .layers import LayerDefs, components, layer_names
from .parser import Node, Statement
from .values import (
    ANGLE_EPS,
    AREA_EPS,
    LEN_EPS,
    Untranslatable,
    bounds,
    opt_cons,
    rb,
    rb_bool,
    rb_str,
)

BEOL_RE = re.compile(r"^(M\d|MET\d|V\d|T4|TM|RV|RDL|CB|COVER|MOM|DEUPAD|AR|SL|SRCK|ALPA|PA|EFU)", re.I)


def connect_calls(names: list[str], by: str | None) -> list[str]:
    """The netter calls for one CONNECT statement."""
    first, *others = (f"lay({rb_str(nm)})" for nm in names)
    if by:
        return [f"s_connect_by(n, {first}, [{', '.join(others)}], lay({rb_str(by)}))"]
    return [f"n.connect({first}, {nm})" for nm in others]


class Emitter:
    def __init__(self, deck: Deck, layers: LayerDefs) -> None:
        self.deck = deck
        self.layers = layers
        self.globals: dict[str, Node] = {}
        for st in deck.statements:
            if st.kind == "assign":
                self.globals[st.target] = st.expr
        self.comp = components(layers.connects)
        self.locals: dict[str, Node] = {}
        # Dependency tracking: what the expression being translated refers to.
        self.cur_refs: set[str] = set()
        self.cur_comps: set[int] = set()
        self.gcode: dict[str, str | Untranslatable | None] = {}
        self.gdeps: dict[str, tuple[set[str], set[int]]] = {}

    # -- names -----------------------------------------------------------------
    @staticmethod
    def local_var(name: str) -> str:
        return "l_" + re.sub(r"[^A-Za-z0-9_]", "_", name)

    def ref(self, name: str) -> str:
        if name in self.locals:
            return self.local_var(name)
        if name in self.globals:
            self.global_ok(name)
        elif name not in self.layers.numbers:
            raise Untranslatable(f"unknown layer {name}")
        self.cur_refs.add(name)
        return f"lay({rb_str(name)})"

    def global_ok(self, name: str) -> None:
        """Translate a global derived layer once; fail the caller if it fails."""
        if name not in self.gcode:
            self.gcode[name] = None  # guards against cycles
            saved = (self.locals, self.cur_refs, self.cur_comps)
            self.locals, self.cur_refs, self.cur_comps = {}, set(), set()
            try:
                self.gcode[name] = self.expr(self.globals[name])
                self.gdeps[name] = (self.cur_refs, self.cur_comps)
            except (Untranslatable, KeyError) as exc:
                self.gcode[name] = Untranslatable(str(exc))
            finally:
                self.locals, self.cur_refs, self.cur_comps = saved
        code = self.gcode[name]
        if code is None:
            raise Untranslatable(f"layer {name} depends on itself")
        if isinstance(code, Untranslatable):
            raise Untranslatable(f"layer {name}: {code}")

    def texts_ref(self, name: str) -> str:
        nums = self.layers.numbers.get(name)
        if not nums:
            raise Untranslatable(f"text layer {name} is not a drawn layer")
        pairs = [p for n in nums for p in self.layers.texts.get(n, []) + self.layers.polys.get(n, [])]
        if not pairs:
            raise Untranslatable(f"text layer {name} has no map")
        return f"s_labels({', '.join(f'[{lyr}, {typ}]' for lyr, typ in dict.fromkeys(pairs))})"

    # -- connectivity ------------------------------------------------------------
    def anchor(self, n: Node, local: dict[str, Node], seen: set[str]) -> str | None:
        """The connected layer whose nets the shapes of n carry."""
        if n.kind == "layer":
            name = n.name
            if name in local:
                return self.anchor(local[name], local, seen)
            if name in self.comp:
                return name
            if name in self.globals and name not in seen:
                seen.add(name)
                return self.anchor(self.globals[name], {}, seen)
            return None
        if n.kind == "STAMP":
            return self.anchor(n.operands[1], local, seen)
        for op in n.operands:
            found = self.anchor(op, local, seen)
            if found:
                return found
        return None

    def netted(self, n: Node) -> tuple[str, int]:
        anchor = self.anchor(n, self.locals, set())
        if anchor is None:
            raise Untranslatable(f"no connected layer under {n!r}"[:120])
        comp = self.comp[anchor]
        for names, by in self.layers.connects:
            if self.comp[names[0]] == comp:
                for nm in names + ([by] if by else []):
                    self.ref(nm)
        self.cur_comps.add(comp)
        self.ref(anchor)
        return f"s_netted({self.expr(n)}, {rb_str(anchor)}, {comp})", comp

    # -- expressions --------------------------------------------------------------
    def expr(self, n: Node) -> str:  # noqa: C901, PLR0911, PLR0912 - one branch per SVRF operation
        k = n.kind
        ops = n.operands
        if k == "layer":
            return self.ref(n.name)
        neg = k.startswith("NOT ")
        base = k[4:] if neg else k
        sneg = rb_bool(neg)
        if k in ("BRACKET", "PAREN"):
            return self.expr(ops[0])
        if k in ("AND", "OR", "XOR", "NOT"):
            if len(ops) != 2:
                raise Untranslatable(f"{k} with {len(ops)} operands")
            fn = {"AND": "s_and", "OR": "s_or", "XOR": "s_xor", "NOT": "s_not"}[k]
            return f"{fn}({self.expr(ops[0])}, {self.expr(ops[1])})"
        if base == "INTERACT":
            if "SINGULAR ONLY" in n.opts and not neg and not n.cons:
                return f"s_interact_singular({self.expr(ops[0])}, {self.expr(ops[1])})"
            if n.opts:
                raise Untranslatable(f"INTERACT {' '.join(n.opts)}")
            lo, hi = bounds(n.cons, 1)
            return f"s_interact({self.expr(ops[0])}, {self.expr(ops[1])}, {sneg}, {rb(lo)}, {rb(hi)})"
        if base == "TOUCH" and n.cons:
            lo, hi = bounds(n.cons, 1)
            return f"s_touch({self.expr(ops[0])}, {self.expr(ops[1])}, {sneg}, {rb(lo)}, {rb(hi)})"
        if base in ("INSIDE", "OUTSIDE", "ENCLOSE", "TOUCH", "CUT"):
            if n.cons:
                raise Untranslatable(f"{k} with a count")
            fn = {"INSIDE": "s_inside", "OUTSIDE": "s_outside", "ENCLOSE": "s_enclose",
                  "TOUCH": "s_touch", "CUT": "s_cut"}[base]
            return f"{fn}({self.expr(ops[0])}, {self.expr(ops[1])}, {sneg})"
        edge_kinds = {
            "INSIDE EDGE": "inside", "OUTSIDE EDGE": "outside", "COIN EDGE": "coin",
            "COINCIDENT EDGE": "coin", "COIN INSIDE EDGE": "coin_inside",
            "COINCIDENT INSIDE EDGE": "coin_inside", "COIN OUTSIDE EDGE": "coin_outside",
            "COINCIDENT OUTSIDE EDGE": "coin_outside", "TOUCH EDGE": "touch",
            "TOUCH INSIDE EDGE": "touch_inside", "TOUCH OUTSIDE EDGE": "touch_outside",
        }
        if base in edge_kinds:
            return f"s_edge_op(:{edge_kinds[base]}, {self.expr(ops[0])}, {self.expr(ops[1])}, {sneg})"
        if k in ("OR EDGE", "AND EDGE", "NOT EDGE"):
            fn = {"OR EDGE": "s_edges_or", "AND EDGE": "s_edges_and", "NOT EDGE": "s_edges_not"}[k]
            return f"{fn}({self.expr(ops[0])}, {self.expr(ops[1])})"
        if base == "WITH EDGE":
            lo, hi = bounds(n.cons, 1)
            return f"s_with_edge({self.expr(ops[0])}, {self.expr(ops[1])}, {sneg}, {rb(lo)}, {rb(hi)})"
        if base == "WITH WIDTH":
            lo, hi = bounds(n.cons, LEN_EPS)
            return f"s_with_width({self.expr(ops[0])}, {rb(lo)}, {rb(hi)}, {sneg})"
        if base == "WITH TEXT":
            return self.with_text(n, neg)
        if base in ("AREA", "PERIMETER", "LENGTH", "ANGLE", "VERTEX"):
            eps = {"AREA": AREA_EPS, "PERIMETER": LEN_EPS, "LENGTH": LEN_EPS, "ANGLE": ANGLE_EPS, "VERTEX": 1}[base]
            lo, hi = bounds(n.cons, eps)
            fn = {"AREA": "s_area", "PERIMETER": "s_perimeter", "LENGTH": "s_length",
                  "ANGLE": "s_angle", "VERTEX": "s_vertex"}[base]
            return f"{fn}({self.expr(ops[0])}, {rb(lo)}, {rb(hi)}, {sneg})"
        if k == "HOLES":
            lo, hi = bounds(n.cons, AREA_EPS)
            inner = rb_bool("INNER" in n.opts)
            empty = rb_bool("EMPTY" in n.opts)
            return f"s_holes({self.expr(ops[0])}, {inner}, {empty}, {rb(lo)}, {rb(hi)})"
        if k == "DONUT":
            lo, hi = bounds(n.cons, 1)
            return f"s_donut({self.expr(ops[0])}, {rb(lo)}, {rb(hi)})"
        if k == "MERGE":
            return f"s_poly({self.expr(ops[0])})"
        if k == "COPY":
            return self.expr(ops[0])
        if k == "EXTENTS":
            return f"s_poly({self.expr(ops[0])}).extents"
        if k == "EXTENT":
            return "extent" if not ops else f"s_extent_of([{self.expr(ops[0])}])"
        if k == "EXTENT DRAWN":
            return self.extent_drawn([o.upper() if o.upper() in ("ORIGINAL", "IGNORE") else o for o in n.opts])
        if k == "DRAWN SKEW":
            drawn = [nm for nm, nums in self.layers.numbers.items() if any(x in self.layers.polys for x in nums)]
            return f"s_drawn_skew([{', '.join(self.ref(nm) for nm in drawn)}])"
        if base == "RECTANGLE":
            return self.rectangle(n, neg)
        if base == "ENCLOSE RECTANGLE":
            nums = [float(x) for x in n.opts if re.fullmatch(r"[\d.]+", x)]
            w, length = nums[0], nums[1] if len(nums) > 1 else nums[0]
            return f"s_enclose_rect({self.expr(ops[0])}, {rb(w)}, {rb(length)}, {sneg})"
        if k == "RECTANGLE ENC":
            return self.rect_enc(n)
        if k == "SIZE":
            return self.size(n)
        if k == "EXPAND EDGE":
            return self.expand_edge(n)
        if k in ("INT", "EXT", "ENC"):
            return self.check(n)
        if k == "CONVEX EDGE":
            return self.convex_edge(n)
        if k == "DFM COPY":
            opts = [o.upper() for o in n.opts]
            if opts not in ([], ["EDGE"], ["REGION"]):
                raise Untranslatable(f"DFM COPY {' '.join(n.opts)}")
            return f"s_edges({self.expr(ops[0])})" if opts == ["EDGE"] else f"s_poly({self.expr(ops[0])})"
        if k == "DFM SPACE":
            return self.dfm_space(n)
        if k == "DFM PROPERTY":
            return self.dfm_property(n)
        if k == "DENSITY":
            return self.density(n)
        if k == "STAMP":
            return f"s_poly({self.expr(ops[0])})"
        if k == "NET AREA RATIO":
            return self.net_ratio(n)
        raise Untranslatable(f"operation {k}")

    def with_text(self, n: Node, neg: bool) -> str:
        pattern = n.opts[0]
        glob = pattern.strip('"?')
        glob = f"*{glob}*" if pattern.startswith("?") else glob
        if pattern.startswith('"') and any(c in glob for c in "*?"):
            raise Untranslatable(f"text pattern {pattern}")
        if n.operands[1].kind != "layer":
            raise Untranslatable("WITH TEXT on a derived text layer")
        texts = self.texts_ref(n.operands[1].name)
        return f"s_with_text({self.expr(n.operands[0])}, {texts}, {rb_str(glob)}, {rb_bool(neg)})"

    def extent_drawn(self, opts: list[str]) -> str:
        if opts[:1] != ["ORIGINAL"] and "IGNORE" in opts:
            k = opts.index("IGNORE")
            ignore = set(opts[k + 1:])
            keep = [nm for nm in opts[:k] if nm not in ignore]
            return f"s_extent_of([{', '.join(self.ref(nm) for nm in keep)}])"
        if opts[:1] == ["ORIGINAL"]:
            ignore = set(opts[2:]) if opts[1:2] == ["IGNORE"] else set()
            if len(opts) > 1 and opts[1:2] != ["IGNORE"]:
                raise Untranslatable(f"EXTENT DRAWN {' '.join(opts)}")
            if not ignore:
                return "extent"
            keep = [nm for nm, nums in self.layers.numbers.items()
                    if nm not in ignore and any(x in self.layers.polys for x in nums)]
        else:
            keep = opts
        return f"s_extent_of([{', '.join(self.ref(nm) for nm in keep)}])"

    def rectangle(self, n: Node, neg: bool) -> str:
        wlo, whi = bounds(n.cons, LEN_EPS)
        llo = lhi = alo = ahi = None
        opts = n.opts
        i = 0
        while i < len(opts):
            word = opts[i].upper()
            if word in ("BY", "ASPECT"):
                cons, i = opt_cons(opts, i + 1)
                if word == "BY":
                    llo, lhi = bounds(cons, LEN_EPS)
                else:
                    alo, ahi = bounds(cons, 1e-6)
            elif word == "ORTHOGONAL ONLY":
                i += 1
            else:
                raise Untranslatable(f"RECTANGLE option {opts[i]}")
        if llo is None and lhi is None and (wlo is not None or whi is not None) and "BY" not in opts:
            llo, lhi = wlo, whi  # RECTANGLE x == w: both sides alike
        return (f"s_rectangle({self.expr(n.operands[0])}, {rb(wlo)}, {rb(whi)}, {rb(llo)}, {rb(lhi)}, "
                f"{rb(alo)}, {rb(ahi)}, {rb_bool(neg)})")

    def rect_enc(self, n: Node) -> str:
        opts = [o.upper() for o in n.opts]
        goods: list[list[tuple[float, bool]]] = []  # (value, OPPOSITE) per side
        outside_also = False
        i = 0
        while i < len(opts):
            w = opts[i]
            if w == "GOOD":
                goods.append([])
            elif re.fullmatch(r"[\d.]+", w):
                if not goods:
                    raise Untranslatable("RECTANGLE ENC value outside GOOD")
                opposite = opts[i + 1:i + 2] == ["OPPOSITE"]
                goods[-1].append((float(w), opposite))
            elif w == "OUTSIDE" and opts[i + 1:i + 2] == ["ALSO"]:
                outside_also = True
                i += 1
            elif w == "ABUT" and opts[i + 1:i + 2] == ["<90"]:
                i += 1
            elif w != "OPPOSITE":
                raise Untranslatable(f"RECTANGLE ENC option {w}")
            i += 1
        if not goods or any(len(g) != 4 for g in goods):
            raise Untranslatable(f"RECTANGLE ENC GOOD sets {goods}")
        sets = ", ".join("[" + ", ".join(rb(v) for v in self.good_set(g)) + "]" for g in goods)
        a, b = n.operands
        return f"s_rect_enc({self.expr(a)}, {self.expr(b)}, [{sets}], {rb_bool(outside_also)})"

    @staticmethod
    def good_set(sides: list[tuple[float, bool]]) -> tuple[float, float, float]:
        """x and y enclosure and the corner distance of a GOOD set."""
        s1, s2, s3, s4 = (v for v, _ in sides)
        if s1 != s3 or s2 != s4:
            raise Untranslatable(f"RECTANGLE ENC GOOD set {sides} with unequal opposite sides")
        corner = max((v for v, opposite in sides if not opposite), default=0.0)
        if corner > min(s1, s2):
            raise Untranslatable(f"RECTANGLE ENC GOOD set {sides}: corner distance above a side's enclosure")
        return s1, s2, corner

    def size(self, n: Node) -> str:
        raw = n.opts[0]
        d = self.layers.variables[raw[1:]] if raw.startswith("$") else float(raw)
        mode = within = step = "nil"
        bevel = ""
        opts = n.opts[1:]
        extra = list(n.operands[1:])
        i = 0
        while i < len(opts):
            o = opts[i]
            if o in ("UNDEROVER", "OVERUNDER"):
                mode = ":" + o.lower()
            elif o == "INSIDE OF":
                within = f"s_poly({self.expr(extra.pop(0))})"
            elif o == "STEP":
                i += 1
                step = rb(float(opts[i]))
            elif o == "BEVEL":
                i += 1
                bevel = f", {int(opts[i])}"
            else:
                raise Untranslatable(f"SIZE option {o}")
            i += 1
        return f"s_size({self.expr(n.operands[0])}, {rb(d)}, {mode}, {within}, {step}{bevel})"

    def expand_edge(self, n: Node) -> str:
        inside = outside = ext = 0.0
        joined = False
        opts = n.opts
        i = 0
        while i < len(opts):
            o = opts[i]
            if o in ("INSIDE BY", "OUTSIDE BY", "BY", "EXTEND BY"):
                v = float(opts[i + 1])
                if o in ("INSIDE BY", "BY"):
                    inside = v
                if o in ("OUTSIDE BY", "BY"):
                    outside = v
                if o == "EXTEND BY":
                    ext = v
                i += 2
            elif o == "CORNER FILL":
                joined = True
                i += 1
            else:
                raise Untranslatable(f"EXPAND EDGE option {o}")
        return f"s_expand_edge({self.expr(n.operands[0])}, {rb(inside)}, {rb(outside)}, {rb(ext)}, {rb_bool(joined)})"

    def check(self, n: Node, kind: str | None = None) -> str:  # noqa: C901, PLR0912
        kind = kind or n.kind.lower()
        if len(n.operands) > 2:
            raise Untranslatable(f"{n.kind} with {len(n.operands)} operands")
        a = n.operands[0]
        b = n.operands[1] if len(n.operands) > 1 else None
        if not n.cons:
            raise Untranslatable(f"{n.kind} without constraint")
        lo, hi = bounds(n.cons, LEN_EPS)
        o: dict[str, str] = {}
        opts = [w.upper() for w in n.opts]
        intersecting = False
        abut_exact = False
        i = 0
        while i < len(opts):
            w = opts[i]
            nxt = opts[i + 1] if i + 1 < len(opts) else None
            if w == "REGION":
                o["region"] = "true"
            elif w == "SINGULAR":
                o["singular"] = "true"
            elif w == "OPPOSITE":
                o["metric"] = ":projection"
            elif w == "SQUARE":
                o["metric"] = ":square"
            elif w == "ABUT":
                cons, i = opt_cons(opts, i + 1)
                o["abut"] = "true"
                if all(op == "<" for op, _ in cons):
                    o["abut_0"] = "true"  # coincident edges count, at distance 0
                for op, v in cons:
                    if op == "<" and v != 90.0:
                        o["angle"] = rb(v)
                    elif (op, v) in ((">", 0.0), ("<", 90.0)):
                        pass
                    elif op == "==" and v == 90.0:
                        abut_exact = True
                    else:
                        raise Untranslatable(f"ABUT {op}{v:g}")
                continue
            elif w == "ANGLED":
                cons, i = opt_cons(opts, i + 1)
                if cons != [("<", 1.0)]:
                    raise Untranslatable(f"ANGLED {cons}")
                o["ortho_only"] = "true"
                continue
            elif w == "INTERSECTING" and nxt == "ONLY":
                intersecting = True
                i += 1
            elif w == "PARA" and nxt == "ONLY":
                o["para"] = "true"
                i += 1
            elif w == "MEASURE" and nxt == "ALL":
                o["measure_all"] = "true"
                i += 1
            elif w in ("OUTSIDE", "INSIDE") and nxt == "ALSO":
                o[f"{w.lower()}_also"] = "true"
                i += 1
            elif w == "OVERLAP":
                o["overlap"] = "true"
            elif w == "NOTCH":
                o["notch"] = "true"
            elif w == "CONNECTED":
                o["net"] = ":eq"
            elif w == "NOT" and nxt == "CONNECTED":
                o["net"] = ":ne"
                i += 1
            elif w == "CORNER" and opts[i + 1:i + 3] == ["TO", "EDGE"]:
                o["corner_to_edge"] = "true"
                i += 2
            else:
                raise Untranslatable(f"{n.kind} option {' '.join(opts[i:i + 3])}")
            i += 1
        if abut_exact and not intersecting and (hi is None or hi > 0.01 + LEN_EPS):
            raise Untranslatable("ABUT == 90 beyond a corner check")
        if intersecting or abut_exact:
            return self.intersecting(kind, a, b, o, hi)
        if a.kind == "PAREN":
            o["negative"] = "true"
        if a.kind == "BRACKET":
            o["bracket"] = ":first"
        if b is not None and b.kind == "BRACKET":
            o["bracket"] = ":second"
        if "net" in o:
            ea, comp_a = self.netted(a)
            eb, comp_b = self.netted(b) if b is not None else ("nil", comp_a)
            if comp_a != comp_b:
                raise Untranslatable("CONNECTED across unconnected layer groups")
        else:
            ea = self.expr(a)
            eb = self.expr(b) if b is not None else "nil"
        args = ", ".join(f"{k}: {v}" for k, v in o.items())
        return f"s_check(:{kind}, {ea}, {eb}, {rb(lo)}, {rb(hi)}, {{{args}}})"

    def intersecting(self, kind: str, a: Node, b: Node | None, o: dict[str, str], hi: float | None) -> str:
        """INT/EXT .. ABUT [== a] INTERSECTING ONLY: corners where edges meet."""
        if b is not None and (a.kind == "BRACKET" or b.kind == "BRACKET"):
            which = ":second" if b.kind == "BRACKET" else ":first"
            if hi is None:
                raise Untranslatable("INTERSECTING ONLY without an upper bound")
            return f"s_intersecting({self.expr(a)}, {self.expr(b)}, {which}, {rb(hi)})"
        if o.get("region") != "true":
            raise Untranslatable("corner check without REGION or [ ] output")
        if b is not None:
            return f"s_meet2({self.expr(a)}, {self.expr(b)})"
        interior = 90.0 if kind == "int" else 270.0  # ABUT == 90 inside or outside
        return f"s_meet({self.expr(a)}, {rb(interior)})"

    def convex_edge(self, n: Node) -> str:
        a = self.expr(n.operands[0])
        opts = [w.upper() for w in n.opts]
        if n.cons:
            lo, hi = bounds(n.cons, 1)
            llo = lhi = None
            if opts:
                cons, end = opt_cons(opts, 2)
                if opts[:2] != ["WITH", "LENGTH"] or end != len(opts):
                    raise Untranslatable(f"CONVEX EDGE form {opts}")
                llo, lhi = bounds(cons, LEN_EPS)
            return f"s_convex_count({a}, {rb(lo)}, {rb(hi)}, {rb(llo)}, {rb(lhi)})"
        ranges: dict[str, tuple[float | None, float | None]] = {}
        i = 0
        while i < len(opts):
            w = opts[i]
            if w in ("ANGLE1", "ANGLE2"):
                cons, i = opt_cons(opts, i + 1)
                ranges[w] = bounds(cons, ANGLE_EPS)
            elif w == "WITH" and opts[i + 1:i + 2] == ["LENGTH"]:
                cons, i = opt_cons(opts, i + 2)
                ranges["LENGTH"] = bounds(cons, LEN_EPS)
            else:
                raise Untranslatable(f"CONVEX EDGE option {w}")
        if set(ranges) - {"LENGTH"} != {"ANGLE1", "ANGLE2"}:
            raise Untranslatable(f"CONVEX EDGE form {opts}")
        r1, r2 = ranges["ANGLE1"], ranges["ANGLE2"]
        if r1 != r2 and not (r1[1] <= r2[0] or r2[1] <= r1[0]):
            raise Untranslatable("CONVEX EDGE overlapping angle ranges")
        llo, lhi = ranges.get("LENGTH", (None, None))
        vals = ", ".join(rb(v) for v in (*r1, *r2, llo, lhi))
        return f"s_convex_angle({a}, {vals})"

    def dfm_space(self, n: Node) -> str:
        opts = [w.upper() for w in n.opts]
        if opts[:1] != ["BY"] or len(opts) < 2 or opts[1] not in ("INT", "EXT", "ENC"):
            raise Untranslatable(f"DFM SPACE {' '.join(n.opts)}")
        rest = Node(n.kind, n.operands, n.cons, n.opts[2:])
        return self.check(rest, opts[1].lower())

    def dfm_property(self, n: Node) -> str:
        expr = next((o for o in n.opts if o.startswith("[")), "")
        m = re.fullmatch(r"\[ (\w+) = LENGTH \( (\w+) \) / LENGTH \( (\w+) \) \]", expr)
        names = [x.name for x in n.operands]
        if not m or len(names) != 3 or [m.group(2), m.group(3)] != names[1:]:
            raise Untranslatable(f"DFM PROPERTY {expr}")
        lo, hi = bounds(n.cons, 1e-9)
        y, ll, ww = (self.expr(x) for x in n.operands)
        return f"s_squares({y}, {ll}, {ww}, {rb(lo)}, {rb(hi)})"

    def density(self, n: Node) -> str:
        if len(n.operands) != 1:
            raise Untranslatable("DENSITY of an expression of several layers")
        opts = n.opts
        window = step = within = None
        backup = False
        grad: tuple[float | None, float | None] | None = None
        i = 0
        while i < len(opts):
            w = opts[i].upper()
            if w in ("WINDOW", "STEP"):
                v = float(opts[i + 1])
                window, step = (v, step) if w == "WINDOW" else (window, v)
                i += 2
            elif w == "GRADIENT":
                cons, i = opt_cons(opts, i + 1)
                grad = bounds(cons, 1e-9)
            elif w in ("BACKUP", "ABSOLUTE"):
                backup = backup or w == "BACKUP"
                i += 1
            elif w == "INSIDE" and [x.upper() for x in opts[i + 1:i + 3]] == ["OF", "LAYER"]:
                within = self.ref(opts[i + 3])
                i += 4
            elif w == "PRINT":
                i += 2
            else:
                raise Untranslatable(f"DENSITY option {opts[i]}")
        a = self.expr(n.operands[0])
        sw = within or "nil"
        if grad is not None:
            if window is None:
                raise Untranslatable("GRADIENT without WINDOW")
            return f"s_density_gradient({a}, {rb(window)}, {rb(grad[0])}, {rb(grad[1])}, {sw})"
        lo, hi = bounds(n.cons, 1e-9)
        return f"s_density({a}, {rb(lo)}, {rb(hi)}, {rb(window)}, {rb(step)}, {sw}, {rb_bool(backup)})"

    def net_ratio(self, n: Node) -> str:
        if n.opts:
            raise Untranslatable(f"NET AREA RATIO {' '.join(n.opts)}"[:100])
        lo, hi = bounds(n.cons, 1e-9)
        first, comp = self.netted(n.operands[0])
        rest = []
        for op in n.operands[1:]:
            code, c = self.netted(op)
            if c != comp:
                raise Untranslatable("NET AREA RATIO across unconnected layer groups")
            rest.append(code)
        return f"s_net_ratio({first}, [{', '.join(rest)}], {rb(lo)}, {rb(hi)})"

    # -- rules and globals -----------------------------------------------------------
    def skip_statement(self, st: Statement) -> bool:
        """Report-only statements a subclass drops; the DRC deck has none."""
        return False

    def rule(self, rule: Rule) -> list[str]:
        self.locals = {}
        desc = " ".join(rule.description)
        group = "beol" if BEOL_RE.match(rule.name) else "feol"
        lines = [f"rule({rb_str(rule.name)}, :{group}) do"]
        statements = [st for st in rule.statements if not self.skip_statement(st)]
        assigns = {st.target: st.expr for st in statements if st.kind == "assign"}
        for st in statements:
            if st.kind not in ("assign", "output"):
                raise Untranslatable(f"statement kind {st.kind}")
        # SVRF layer assignments are order-free: emit them dependencies first.
        done: list[str] = []

        def visit(name: str, path: tuple[str, ...]) -> None:
            if name in done:
                return
            if name in path:
                raise Untranslatable(f"local layer cycle through {name}")
            for dep in sorted(layer_names(assigns[name]) & set(assigns)):
                visit(dep, (*path, name))
            done.append(name)

        for name in assigns:
            visit(name, ())
        for name in done:
            code = self.expr(assigns[name])
            self.locals[name] = assigns[name]
            lines.append(f"  {self.local_var(name)} = {code}")
        outputs = [st for st in statements if st.kind == "output"]
        if not outputs:
            raise Untranslatable("rule has no output")
        lines += [f"  out({rb_str(rule.name)}, {rb_str(desc)}, {self.expr(st.expr)})" for st in outputs]
        lines.append("end")
        return lines

    def connect_steps(self) -> list[str]:
        """Step-wise connectivity; only the antenna deck has it."""
        return []

    def global_defs(self, refs: set[str], comps: set[int]) -> list[str]:
        """Inputs, derived layers and netters the given rules need."""
        refs, comps = set(refs), set(comps)
        todo = sorted(refs)
        while todo:
            name = todo.pop()
            if name in self.gdeps:
                more, mcomps = self.gdeps[name]
                comps |= mcomps
                todo += sorted(more - refs)
                refs |= more
        lines: list[str] = []
        for name in sorted(refs):
            if name in self.globals:
                code = self.gcode[name]
            else:
                pairs = [p for num in self.layers.numbers[name] for p in self.layers.polys.get(num, [])]
                code = " + ".join(f"polygons({lyr}, {typ})" for lyr, typ in pairs) or "s_empty"
            lines.append(f"defl({rb_str(name)}) {{ {code} }}")
        for comp in sorted(comps):
            lines.append(f"defnet({comp}) do |n|")
            for names, by in self.layers.connects:
                if self.comp[names[0]] == comp:
                    lines += [f"  {call}" for call in connect_calls(names, by)]
            lines.append("end")
        return lines


@dataclass
class Translation:
    emitter: Emitter
    body: list[str]
    status: dict[str, str]
    refs: set[str]
    comps: set[int]


def translate(deck: Deck, layers: LayerDefs, only: set[str] | None = None,
              emitter: type[Emitter] | None = None) -> Translation:
    """Rule blocks for the deck's rules (or ``only``) and each rule's status."""
    em = (emitter or Emitter)(deck, layers)
    tr = Translation(em, [], {}, set(), set())
    for rule in deck.rules:
        if only is not None and rule.name not in only:
            continue
        em.cur_refs, em.cur_comps = set(), set()
        try:
            tr.body += em.rule(rule)
            tr.status[rule.name] = "generated"
            tr.refs |= em.cur_refs
            tr.comps |= em.cur_comps
        except (Untranslatable, KeyError) as exc:
            tr.status[rule.name] = f"untranslated: {exc}"
    return tr


def render(header: list[str], prelude: Path, tr: Translation) -> str:
    defs = tr.emitter.global_defs(tr.refs, tr.comps) + tr.emitter.connect_steps()
    return "\n".join([*header, prelude.read_text(), *defs, "", *tr.body, ""])
