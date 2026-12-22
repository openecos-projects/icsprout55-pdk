"""Parse the SVRF layer-operation subset used by the ICS55 Calibre deck.

The parser builds a small AST (``Node``) that the KLayout emitter walks. It
covers the statements of the TVF-expanded deck: global derived layers, rule
check bodies (local layers, OUTLAYER and bare output expressions), CONNECT and
LAYER/LAYER MAP. Unknown syntax raises ``SvrfSyntaxError`` with the statement,
so nothing is skipped silently.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

CMP_OPS = ("<=", ">=", "==", "!=", "<", ">")
_TOKEN_RE = re.compile(
    r'\s*(?:(?P<str>"[^"]*"|\?[^?\s]*\?)|(?P<num>(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?)'
    r"|(?P<op><=|>=|==|!=|!!|<|>|=|\(|\)|\[|\]|\{|\}|,|\+|-|\*|/|!)"
    r"|(?P<name>[A-Za-z_$][A-Za-z0-9_$.:]*))"
)
# Keywords are case-insensitive in SVRF; layer names keep their spelling.
KEYWORDS = frozenset(
    "AND OR XOR NOT INTERACT INSIDE OUTSIDE ENCLOSE TOUCH CUT COIN COINCIDENT EDGE WITH WIDTH TEXT "
    "SIZE BY AREA PERIMETER LENGTH ANGLE VERTEX HOLES INNER EMPTY DONUT COPY MERGE EXTENT EXTENTS "
    "DRAWN ORIGINAL IGNORE EXPAND EXTEND CORNER FILL STAMP NET RATIO ACCUMULATE RECTANGLE ASPECT "
    "ORTHOGONAL ONLY GOOD EXT INT ENC INTERNAL EXTERNAL ENCLOSURE DENSITY DFM CONVEX OFFGRID ABUT "
    "SINGULAR REGION OPPOSITE SQUARE PROJECTING PARALLEL ALSO OVERLAP MEASURE ALL INTERSECTING "
    "UNDEROVER OVERUNDER STEP TRUNCATE OF LAYER WINDOW PRINT".split()
)
_SYNONYMS = {"INTERNAL": "INT", "EXTERNAL": "EXT", "ENCLOSURE": "ENC"}

# Binary layer operations; each may be preceded by NOT.
POLY_INFIX = ("AND", "OR", "XOR", "INTERACT", "INSIDE", "OUTSIDE", "ENCLOSE", "TOUCH", "CUT")
# Edge operations spelled with a trailing EDGE keyword.
EDGE_INFIX_HEADS = ("INSIDE", "OUTSIDE", "COIN", "COINCIDENT", "TOUCH")
# Prefix operations whose options run to the end of the enclosing group.
GREEDY_PREFIX = ("EXT", "INT", "ENC", "DENSITY", "DFM", "CONVEX", "OFFGRID", "DRAWN")


# Options that take their own constraint in dimensional checks.
OPTION_CONSTRAINED = frozenset({
    "ABUT", "PROJECTING", "ANGLED", "LENGTH", "WINDOW", "EXTENDED", "GRADIENT", "ANGLE1", "ANGLE2", "LENGTH1", "LENGTH2",
})


class SvrfSyntaxError(ValueError):
    pass


@dataclass
class Node:
    """One layer operation. ``kind`` names it; operands are Nodes; ``cons``
    holds (op, value) constraints; ``opts`` keeps the remaining keywords and
    numbers in source order."""

    kind: str
    operands: list[Node] = field(default_factory=list)
    cons: list[tuple[str, float]] = field(default_factory=list)
    opts: list[str] = field(default_factory=list)
    name: str = ""

    def __repr__(self) -> str:  # compact, for error messages and tests
        if self.kind == "layer":
            return self.name
        parts = [self.kind]
        parts += [repr(o) for o in self.operands]
        parts += [f"{op}{val:g}" for op, val in self.cons]
        parts += self.opts
        return "(" + " ".join(parts) + ")"


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    pos = 0
    text = text.rstrip()
    while pos < len(text):
        m = _TOKEN_RE.match(text, pos)
        if not m or m.end() == pos:
            raise SvrfSyntaxError(f"cannot tokenize at {text[pos:pos + 30]!r} in {text!r}")
        tok = m.group(m.lastgroup)
        if m.lastgroup == "name" and tok.upper() in KEYWORDS:
            tok = _SYNONYMS.get(tok.upper(), tok.upper())
        tokens.append(tok)
        pos = m.end()
    return tokens


def _is_num(tok: str | None) -> bool:
    return tok is not None and re.fullmatch(r"-?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?", tok) is not None


class Parser:
    def __init__(self, tokens: list[str], source: str) -> None:
        self.toks = tokens
        self.i = 0
        self.source = source

    # -- token helpers -------------------------------------------------
    def peek(self, k: int = 0) -> str | None:
        j = self.i + k
        return self.toks[j] if j < len(self.toks) else None

    def take(self, expected: str | None = None) -> str:
        tok = self.peek()
        if tok is None or (expected is not None and tok != expected):
            self.fail(f"expected {expected or 'token'}, got {tok}")
        self.i += 1
        return tok

    def accept(self, *words: str) -> bool:
        if all(self.peek(k) == w for k, w in enumerate(words)):
            self.i += len(words)
            return True
        return False

    def fail(self, msg: str) -> None:
        raise SvrfSyntaxError(f"{msg} at token {self.i} in: {self.source}")

    def at_group_end(self) -> bool:
        return self.peek() in (None, ")", "]")

    # -- numbers and constraints -----------------------------------------
    def at_number(self, k: int = 0) -> bool:
        tok = self.peek(k)
        if tok == "-" and _is_num(self.peek(k + 1)):
            return True
        if _is_num(tok):
            return True
        if tok != "(":
            return False
        j = k + 1
        while self.peek(j) not in (None, ")"):
            if not (_is_num(self.peek(j)) or self.peek(j) in ("+", "-", "*", "/", "(")):
                return False
            j += 1
        return self.peek(j) == ")"

    def number(self) -> float:
        """A literal, a literal followed by + - * / literals, or a
        parenthesized arithmetic expression of literals."""
        if not self.accept("("):
            sign = -1.0 if self.accept("-") else 1.0
            value = sign * float(self.take())
            while self.peek() in ("+", "-", "*", "/") and _is_num(self.peek(1)):
                op = self.take()
                rhs = float(self.take())
                value = {"+": value + rhs, "-": value - rhs, "*": value * rhs, "/": value / rhs}[op]
            return value
        expr = []
        depth = 1
        while depth:
            tok = self.take()
            depth += {"(": 1, ")": -1}.get(tok, 0)
            if depth:
                expr.append(tok)
        if not re.fullmatch(r"[\d.eE+\-*/() ]+", " ".join(expr)):
            self.fail(f"bad arithmetic {expr}")
        return float(eval(" ".join(expr), {"__builtins__": {}}))  # noqa: S307 - digits and + - * / only

    def constraint(self) -> list[tuple[str, float]]:
        cons: list[tuple[str, float]] = []
        while self.peek() in CMP_OPS and self.at_number(1):
            op = self.take()
            cons.append((op, self.number()))
        return cons

    # -- expressions ---------------------------------------------------
    def expr(self) -> Node:
        left = self.term()
        while True:
            node = self.infix(left)
            if node is None:
                return left
            left = node

    def infix(self, left: Node) -> Node | None:
        start = self.i
        neg = self.accept("NOT")
        tok = self.peek()
        if tok is None:
            self.i = start
            return None
        # Edge operations: [NOT] INSIDE EDGE / OUTSIDE EDGE / COIN [INSIDE|OUTSIDE] EDGE ...
        if tok in EDGE_INFIX_HEADS:
            words = [tok]
            j = 1
            if self.peek(j) in ("INSIDE", "OUTSIDE") and tok in ("COIN", "COINCIDENT", "TOUCH"):
                words.append(self.peek(j))
                j += 1
            if self.peek(j) == "EDGE":
                self.i += j + 1
                kind = ("NOT " if neg else "") + " ".join([*words, "EDGE"])
                right = self.term()
                return Node(kind, [left, right], opts=self.trailing_opts())
        if tok == "WITH":
            what = self.peek(1)
            self.i += 2
            if what == "WIDTH":
                return Node(("NOT " if neg else "") + "WITH WIDTH", [left], self.constraint())
            if what == "EDGE":
                return Node(("NOT " if neg else "") + "WITH EDGE", [left, self.term()], self.constraint())
            if what == "TEXT":
                text = self.take()
                layer = self.term()
                return Node(("NOT " if neg else "") + "WITH TEXT", [left, layer], opts=[text, *self.trailing_opts()])
            self.fail(f"unknown WITH {what}")
        if tok in ("OR", "AND", "NOT") and self.peek(1) == "EDGE":
            self.i += 2
            return Node(tok + " EDGE", [left, self.term()])
        if tok == "SIZE" and self.peek(1) == "BY" and not neg:
            # Postfix spelling ``A SIZE BY d``.
            self.i += 2
            return Node("SIZE", [left], opts=[f"{self.number():g}"])
        if tok == "CONVEX" and self.peek(1) == "EDGE" and not neg:
            self.i += 2
            node = self.greedy("CONVEX EDGE")
            node.operands.insert(0, left)
            return node
        if tok in POLY_INFIX:
            self.i += 1
            kind = ("NOT " if neg else "") + tok
            if tok == "INSIDE" and self.accept("OF", "LAYER"):
                kind += " OF LAYER"
            right = self.term()
            return Node(kind, [left, right], self.constraint(), self.trailing_opts())
        if neg:
            # Plain boolean A NOT B.
            right = self.term()
            return Node("NOT", [left, right])
        self.i = start
        return None

    def trailing_opts(self) -> list[str]:
        opts: list[str] = []
        while True:
            if self.accept("SINGULAR", "ONLY"):
                opts.append("SINGULAR ONLY")
            elif self.accept("BY", "NET"):
                opts.append("BY NET")
            elif self.accept("ALSO"):
                opts.append("ALSO")
            elif self.accept("ONLY"):
                opts.append("ONLY")
            elif self.peek() == "ENDPOINT" and self.peek(1) in ("ONLY", "ALSO"):
                opts.append("ENDPOINT " + self.peek(1))
                self.i += 2
            elif self.peek() == "EVEN" or self.peek() == "ODD":
                opts.append(self.take())
            else:
                return opts

    def operand(self) -> Node:
        return self.term()

    def term(self) -> Node:
        tok = self.peek()
        if tok is None:
            self.fail("unexpected end")
        if tok == "(":
            self.take("(")
            node = self.expr()
            self.take(")")
            return node
        if tok == "[":
            self.take("[")
            node = self.expr()
            self.take("]")
            return Node("BRACKET", [node])
        prefix = self.prefix_binary()
        if prefix is not None:
            return prefix
        if tok == "NOT" and self.peek(1) in ("ANGLE", "LENGTH", "AREA", "PERIMETER", "VERTEX"):
            self.take()
            inner = self.term()
            inner.kind = "NOT " + inner.kind
            return inner
        if tok == "NOT" and self.peek(1) == "ENCLOSE" and self.peek(2) == "RECTANGLE":
            self.take()
            inner = self.term()
            inner.kind = "NOT ENCLOSE RECTANGLE"
            return inner
        if tok == "NOT" and self.peek(1) == "RECTANGLE":
            self.i += 2
            return self.rectangle(negated=True)
        if tok == "RECTANGLE":
            self.take()
            if self.accept("ENC"):
                return self.greedy("RECTANGLE ENC")
            return self.rectangle(negated=False)
        if tok == "ENCLOSE" and self.peek(1) == "RECTANGLE":
            self.i += 2
            node = Node("ENCLOSE RECTANGLE", [self.operand()])
            while _is_num(self.peek()):
                node.opts.append(self.take())
            if self.accept("ORTHOGONAL", "ONLY"):
                node.opts.append("ORTHOGONAL ONLY")
            return node
        if tok == "SIZE":
            self.take()
            node = Node("SIZE", [self.operand()])
            self.take("BY")
            if self.at_number():
                node.opts.append(f"{self.number():g}")
            else:
                node.opts.append("$" + self.take())  # VARIABLE reference
            while True:
                if self.peek() in ("INSIDE", "OUTSIDE") and self.peek(1) == "OF":
                    node.opts.append(self.take() + " OF")
                    self.take("OF")
                    node.operands.append(self.operand())
                elif self.peek() in ("STEP", "TRUNCATE"):
                    node.opts.append(self.take())
                    node.opts.append(self.take())
                elif self.peek() in ("UNDEROVER", "OVERUNDER", "BEVEL"):
                    node.opts.append(self.take())
                    if _is_num(self.peek()):
                        node.opts.append(self.take())
                else:
                    return node
        if tok in ("AREA", "PERIMETER", "LENGTH", "ANGLE", "VERTEX"):
            self.take()
            node = Node(tok, [self.operand()], self.constraint())
            if not node.cons:
                self.fail(f"{tok} needs a constraint")
            return node
        if tok == "HOLES":
            self.take()
            node = Node("HOLES", [self.operand()])
            while self.peek() in ("INNER", "EMPTY"):
                node.opts.append(self.take())
            node.cons = self.constraint()
            return node
        if tok == "DONUT":
            self.take()
            return Node("DONUT", [self.operand()], self.constraint())
        if tok in ("COPY", "MERGE", "EXTENTS", "FLATTEN", "INSIDE"):
            if tok == "INSIDE":
                self.fail("INSIDE without left operand")
            self.take()
            return Node(tok, [self.operand()])
        if tok == "EXTENT":
            self.take()
            if self.at_group_end():
                return Node("EXTENT")
            if self.peek() == "DRAWN":
                # EXTENT DRAWN [ORIGINAL] [IGNORE L ...] | EXTENT DRAWN L1 L2 ...
                node = Node("EXTENT DRAWN")
                self.take("DRAWN")
                while not self.at_group_end():
                    node.opts.append(self.take())
                return node
            return Node("EXTENT", [self.operand()])
        if tok == "EXPAND" and self.peek(1) == "EDGE":
            self.i += 2
            node = Node("EXPAND EDGE", [self.operand()])
            while True:
                if self.peek() in ("INSIDE", "OUTSIDE") and self.peek(1) == "BY":
                    side = self.take()
                    self.take("BY")
                    node.opts += [side + " BY", f"{self.number():g}"]
                elif self.accept("BY"):
                    node.opts += ["BY", f"{self.number():g}"]
                elif self.accept("EXTEND", "BY"):
                    node.opts += ["EXTEND BY", f"{self.number():g}"]
                elif self.accept("CORNER", "FILL"):
                    node.opts.append("CORNER FILL")
                else:
                    return node
        if tok == "STAMP":
            self.take()
            node = Node("STAMP", [self.operand()])
            self.take("BY")
            node.operands.append(self.operand())
            return node
        if tok == "NET" and self.peek(1) == "AREA" and self.peek(2) == "RATIO":
            self.i += 3
            return self.greedy("NET AREA RATIO", already=True)
        if tok == "NET":
            self.take()
            node = Node("NET", [self.operand()])
            while self.peek() is not None and self.peek().startswith('"'):
                node.opts.append(self.take())
            return node
        if tok in GREEDY_PREFIX:
            self.take()
            if tok == "CONVEX":
                self.take("EDGE")
                return self.greedy("CONVEX EDGE")
            if tok == "DFM":
                return self.greedy("DFM " + self.take())
            if tok == "DRAWN":
                return Node("DRAWN " + self.take())
            return self.greedy(tok)
        if _is_num(tok):
            self.fail(f"unexpected number {tok}")
        if tok.startswith('"'):
            self.fail(f"unexpected string {tok}")
        self.take()
        return Node("layer", name=tok)

    def prefix_binary(self) -> Node | None:
        """SVRF also writes binary operations as prefix: ``OR A B C``,
        ``AND A B``, ``OUTSIDE EDGE A B``, ``WITH WIDTH A == 1``."""
        start = self.i
        neg = self.accept("NOT")
        tok = self.peek()
        if tok in ("AND", "OR", "XOR") and self.peek(1) != "EDGE":
            self.take()
            operands = [self.term()]
            while not self.at_group_end() and not self.is_infix_start():
                operands.append(self.term())
            if neg or len(operands) < 2:
                self.i = start
                return None
            node = operands[0]
            for other in operands[1:]:
                node = Node(tok, [node, other])
            return node
        if tok in ("AND", "OR", "NOT") and self.peek(1) == "EDGE" and not neg:
            self.i += 2
            left = self.term()
            return Node(tok + " EDGE", [left, self.term()])
        if tok in EDGE_INFIX_HEADS:
            words = [tok]
            j = 1
            if self.peek(j) in ("INSIDE", "OUTSIDE") and tok in ("COIN", "COINCIDENT", "TOUCH"):
                words.append(self.peek(j))
                j += 1
            if self.peek(j) == "EDGE":
                self.i += j + 1
                left = self.term()
                right = self.term()
                return Node(("NOT " if neg else "") + " ".join([*words, "EDGE"]), [left, right])
        if tok in ("INTERACT", "INSIDE", "OUTSIDE", "ENCLOSE", "TOUCH", "CUT") and self.peek(1) not in ("EDGE", "OF", "RECTANGLE"):
            self.take()
            left = self.term()
            right = self.term()
            return Node(("NOT " if neg else "") + tok, [left, right], self.constraint(), self.trailing_opts())
        if tok == "WITH" and self.peek(1) == "TEXT":
            self.i += 2
            layer = self.term()
            text = self.take()
            texts = self.term()
            return Node(("NOT " if neg else "") + "WITH TEXT", [layer, texts], opts=[text])
        if tok == "WITH" and self.peek(1) in ("WIDTH", "EDGE"):
            what = self.peek(1)
            self.i += 2
            operands = [self.term()]
            if what == "EDGE":
                operands.append(self.term())
            return Node(("NOT " if neg else "") + "WITH " + what, operands, self.constraint())
        self.i = start
        return None

    def is_infix_start(self) -> bool:
        tok = self.peek()
        if tok == "NOT":
            tok = self.peek(1)
        return tok in POLY_INFIX or tok in EDGE_INFIX_HEADS or tok == "WITH" or self.peek() == "NOT"

    def rectangle(self, negated: bool) -> Node:
        node = Node(("NOT " if negated else "") + "RECTANGLE", [self.operand()])
        node.cons = self.constraint()
        if self.accept("BY"):
            node.opts.append("BY")
            node.opts += [f"{op}{v:g}" for op, v in self.constraint()]
        while True:
            if self.accept("ASPECT"):
                node.opts.append("ASPECT")
                node.opts += [f"{op}{v:g}" for op, v in self.constraint()]
            elif self.accept("ORTHOGONAL", "ONLY"):
                node.opts.append("ORTHOGONAL ONLY")
            else:
                return node

    def greedy(self, kind: str, already: bool = False) -> Node:
        """Operands are layer terms; everything after them, up to the end of
        the enclosing group, is kept as constraint/option tokens."""
        node = Node(kind)
        # INT (a) b: a layer name alone in parentheses asks for the edges of a
        # that are not part of a pair.
        if kind in ("INT", "EXT", "ENC") and self.peek() == "(" and self.peek(2) == ")":
            node.operands.append(Node("PAREN", [self.operand()]))
        while not self.at_group_end() and self.peek() not in CMP_OPS and not self.is_option_word(self.peek()):
            node.operands.append(self.operand())
        owner = False  # the last option word takes constraints (ABUT<90, ANGLE1 >= 89 <= 91)
        while not self.at_group_end():
            if self.peek() in CMP_OPS and self.at_number(1):
                op = self.take()
                value = self.number()
                if owner:
                    node.opts.append(f"{op}{value:g}")
                else:
                    node.cons.append((op, value))
                continue
            owner = self.peek() in OPTION_CONSTRAINED
            if self.peek() == "[" and kind in ("NET AREA RATIO", "DFM PROPERTY"):
                node.opts.append(self.raw_group())
            elif self.peek() == "[" or self.peek() == "(":
                node.operands.append(self.operand())
            else:
                node.opts.append(self.take())
        return node

    def raw_group(self) -> str:
        """Keep a bracketed property/ratio expression verbatim."""
        depth = 0
        out = []
        while True:
            tok = self.take()
            depth += {"[": 1, "]": -1}.get(tok, 0)
            out.append(tok)
            if depth == 0:
                return " ".join(out)

    @staticmethod
    def is_option_word(tok: str | None) -> bool:
        return tok in {
            "ABUT", "SINGULAR", "REGION", "OPPOSITE", "SQUARE", "PROJECTING", "PARALLEL",
            "INSIDE", "OUTSIDE", "OVERLAP", "MEASURE", "INTERSECTING", "CONNECTED", "NOT",
            "EXCLUDE", "NOTCH", "ACUTE", "CORNER", "WINDOW", "STEP", "PRINT", "BACKUP",
            "RDB", "GRADIENT", "ABSOLUTE", "RELATIVE", "ACCUMULATE", "ANGLED", "LENGTH",
            "WITH", "BY", "COUNT", "SPACE", "TRUNCATE", "MAGNITUDE", "INCREMENTAL", "ALSO",
            "ONLY", "PERPENDICULAR", "SHIELDED", "PERP", "GOOD", "ORTHOGONAL", "INSIDE",
            "ANGLE1", "ANGLE2", "LENGTH1", "LENGTH2", "EDGE",
        } or _is_num(tok) or (tok is not None and tok.startswith('"'))


def parse_expr(text: str) -> Node:
    parser = Parser(tokenize(text), text)
    node = parser.expr()
    if parser.peek() is not None:
        parser.fail(f"trailing {parser.peek()}")
    return node


@dataclass
class Statement:
    kind: str  # "assign", "output", "connect", "layer", "layer_map", "other"
    target: str = ""
    expr: Node | None = None
    text: str = ""


_ASSIGN_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_:]*)\s*=(?!=)\s*(.*)$", re.S)


def parse_statement(text: str) -> Statement:
    s = text.strip()
    m = _ASSIGN_RE.match(s)
    if m:
        return Statement("assign", m.group(1), parse_expr(m.group(2)), s)
    if s.startswith("OUTLAYER "):
        body = s[len("OUTLAYER "):].strip()
        if body.startswith("RDB "):
            return Statement("rdb", text=body)  # antenna result-database printout
        if body.startswith("["):
            return Statement("rdb_expr", text=body)  # antenna ratio printout
        return Statement("output", expr=parse_expr(body), text=s)
    head = s.split()[0]
    if s.startswith("LAYER MAP"):
        return Statement("layer_map", text=s)
    if head in ("LAYER", "CONNECT", "SCONNECT", "TEXT", "ATTACH", "VARIABLE", "LAYOUT", "DRC",
                "PRECISION", "RESOLUTION", "FLAG", "VIRTUAL", "TEXT", "GROUP", "LVS",
                "DMACRO", "CMACRO", "EXCLUDE", "LABEL", "INCLUDE", "TITLE", "SVRF"):
        return Statement("directive", text=s)
    return Statement("output", expr=parse_expr(s), text=s)
