"""The deck's layer table: LAYER and LAYER MAP numbers, VARIABLEs and CONNECTs."""

from __future__ import annotations

from dataclasses import dataclass, field

from .deck import Deck
from .parser import Node


@dataclass
class LayerDefs:
    numbers: dict[str, list[int]] = field(default_factory=dict)  # LAYER name -> numbers
    polys: dict[int, list[tuple[int, int]]] = field(default_factory=dict)  # number -> (layer, datatype)
    texts: dict[int, list[tuple[int, int]]] = field(default_factory=dict)  # number -> (layer, texttype)
    variables: dict[str, float] = field(default_factory=dict)
    connects: list[tuple[list[str], str | None]] = field(default_factory=list)  # (layers, BY layer)


def read_layers(deck: Deck) -> LayerDefs:
    defs = LayerDefs()
    for st in deck.statements:
        words = st.text.split()
        if st.kind == "layer_map":
            # LAYER MAP <layer> DATATYPE|TEXTTYPE <type> <number>
            gds, kind, typ, num = int(words[2]), words[3].upper(), int(words[4]), int(words[5])
            target = defs.texts if kind == "TEXTTYPE" else defs.polys
            target.setdefault(num, []).append((gds, typ))
        elif st.kind != "directive":
            continue
        elif words[0] == "LAYER" and len(words) >= 3 and words[1] != "MAP":
            defs.numbers[words[1]] = [int(w) for w in words[2:]]
        elif words[0] == "VARIABLE":
            defs.variables[words[1]] = float(words[2])
        elif words[0] == "CONNECT":
            names = words[1:]
            by = None
            if "BY" in names:
                k = names.index("BY")
                names, by = names[:k], names[k + 1]
            defs.connects.append((names, by))
    return defs


def components(connects: list[tuple[list[str], str | None]]) -> dict[str, int]:
    """Connected groups of CONNECT layers: layer name -> group index."""
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        while parent.setdefault(x, x) != x:
            x = parent[x]
        return x

    for names, by in connects:
        for n in names[1:] + ([by] if by else []):
            parent[find(n)] = find(names[0])
    roots = sorted({find(n) for n in parent})
    return {n: roots.index(find(n)) for n in parent}


def layer_names(n: Node) -> set[str]:
    if n.kind == "layer":
        return {n.name}
    out: set[str] = set()
    for op in n.operands:
        out |= layer_names(op)
    return out
