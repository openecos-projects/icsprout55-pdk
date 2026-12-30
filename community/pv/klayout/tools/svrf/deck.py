"""Split a TVF-expanded SVRF deck into global statements and rule checks."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .parser import Statement, parse_statement

_HEADER_RE = re.compile(r"^\s*([A-Za-z0-9_.:]+)\s+\{\s*$")


@dataclass
class Rule:
    name: str
    description: list[str] = field(default_factory=list)
    statements: list[Statement] = field(default_factory=list)
    position: int = 0  # number of global statements before the rule


@dataclass
class Deck:
    statements: list[Statement] = field(default_factory=list)
    rules: list[Rule] = field(default_factory=list)
    macros: dict[str, list[str]] = field(default_factory=dict)


def _logical_lines(lines: list[str]) -> list[str]:
    return [text for _, text in _numbered_logical_lines(lines)]


def _numbered_logical_lines(lines: list[str]) -> list[tuple[int, str]]:
    """Join physical lines until parentheses and brackets balance; each
    statement comes with the index of its first line."""
    buf = ""
    start = 0
    pending: list[tuple[int, str]] = []
    for idx, raw in enumerate(lines):
        line = raw.split("//", 1)[0].rstrip()
        if not line.strip():
            continue
        stripped = line.strip()
        # RECTANGLE ENC lists its GOOD clauses on continuation lines.
        words = stripped.split()
        if pending and words[0] in ("GOOD", "OPPOSITE") and len(words) > 1 and words[1] != "=":
            pending[-1] = (pending[-1][0], f"{pending[-1][1]} {stripped}")
            continue
        if not buf:
            start = idx
        buf = f"{buf} {stripped}" if buf else stripped
        depth = buf.count("(") - buf.count(")") + buf.count("[") - buf.count("]")
        if depth <= 0:
            pending.append((start, buf))
            buf = ""
    if buf:
        pending.append((start, buf))
    return pending


def _expand_macros(body: list[str], macros: dict[str, list[str]]) -> list[str]:
    """Replace ``CMACRO name args`` with the DMACRO body, arguments
    substituted for the parameters as whole words."""
    out: list[str] = []
    for line in body:
        words = line.split()
        if not words or words[0] != "CMACRO":
            out.append(line)
            continue
        name, args = words[1], words[2:]
        header, *lines = macros[name]
        params = header.split()[2:-1]
        if len(params) != len(args):
            raise ValueError(f"CMACRO {name}: {len(args)} arguments for {len(params)} parameters")
        mapping = dict(zip(params, args, strict=True))
        pattern = re.compile(r"\b(" + "|".join(map(re.escape, params)) + r")\b")
        out += [pattern.sub(lambda m: mapping[m.group(1)], ln) for ln in lines]
    return out


def read_deck(text: str) -> Deck:
    deck = Deck()
    lines = text.splitlines()
    i = 0
    top: list[str] = []
    while i < len(lines):
        line = lines[i]
        if line.lstrip().startswith("DMACRO"):
            name = line.split()[1]
            body = []
            i += 1
            while lines[i].strip() != "}":
                body.append(lines[i])
                i += 1
            deck.macros[name] = [line, *body]
            i += 1
            continue
        m = _HEADER_RE.match(line)
        if m:
            rule = Rule(m.group(1), position=len(top))
            body: list[str] = []
            i += 1
            while lines[i].strip() != "}":
                stripped = lines[i].strip()
                if stripped.startswith("@"):
                    rule.description.append(stripped[1:].strip())
                elif not stripped.startswith("#"):
                    body.append(lines[i])
                i += 1
            body = _expand_macros(body, deck.macros)
            rule.statements = [parse_statement(s) for s in _logical_lines(body)]
            deck.rules.append(rule)
            i += 1
            continue
        if not line.strip().startswith("#"):
            top.append(line)
        i += 1
    numbered = _numbered_logical_lines(top)
    deck.statements = [parse_statement(s) for _, s in numbered]
    # Rule positions count global statements, not lines.
    starts = [idx for idx, _ in numbered]
    for rule in deck.rules:
        rule.position = sum(1 for idx in starts if idx < rule.position)
    return deck


def merge_variants(decks: dict[str, Deck], default: str) -> tuple[Deck, dict[str, list[str]]]:
    """One deck with the rules of every variant, and the variants of each rule that not all have.

    Variants may add or drop rules. A rule or layer that differs between them is an error:
    a merged deck could only hold one version of it.
    """
    base = decks[default]
    rules = list(base.rules)
    for value, deck in decks.items():
        if deck.statements != base.statements:
            raise ValueError(f"variant {value} changes the layers, not only the rules")
        at = 0
        for rule in deck.rules:
            same = next((i for i, r in enumerate(rules) if r.name == rule.name), None)
            if same is None:
                rules.insert(at, rule)
                at += 1
            elif rules[same] != rule:
                raise ValueError(f"variant {value} changes rule {rule.name}")
            else:
                at = same + 1
    has = {value: {r.name for r in deck.rules} for value, deck in decks.items()}
    only = {r.name: [v for v in decks if r.name in has[v]] for r in rules}
    return (Deck(base.statements, rules, base.macros),
            {name: values for name, values in only.items() if len(values) < len(decks)})
