"""Unit tests for the SVRF parser behind the generated KLayout DRC deck."""

import shutil
import sys
from pathlib import Path

import pytest

PDK_ROOT = Path(__file__).resolve().parent.parent
TOOLS = PDK_ROOT / "pv" / "klayout" / "tools"
sys.path.insert(0, str(TOOLS))

from svrf.deck import merge_variants, read_deck  # noqa: E402
from svrf.emit import Emitter  # noqa: E402
from svrf.ifdef import apply_ifdefs, switch_values  # noqa: E402
from svrf.parser import SvrfSyntaxError, parse_expr, parse_statement  # noqa: E402
from svrf.source import CALIBRE_ANT, CALIBRE_DRC, load  # noqa: E402
from svrf.values import Untranslatable  # noqa: E402


@pytest.mark.parametrize(
    ("text", "tree"),
    [
        ("A NOT B", "(NOT A B)"),
        ("(A NOT B) NOT INSIDE NODRC", "(NOT INSIDE (NOT A B) NODRC)"),
        ("OR A B C", "(OR (OR A B) C)"),
        ("PSUB INTERACT AA > 1", "(INTERACT PSUB AA >1)"),
        ("SIZE X BY -1", "(SIZE X -1)"),
        ("SIZE X BY (1.5 + 0.01)", "(SIZE X 1.51)"),
        ("X SIZE BY 2.5", "(SIZE X 2.5)"),
        ("AREA (HOLES X INNER) < 0.012", "(AREA (HOLES X INNER) <0.012)"),
        ("EXPAND EDGE X OUTSIDE BY 0.18", "(EXPAND EDGE X OUTSIDE BY 0.18)"),
        ("INT LVTN < 0.18 ABUT<90 REGION", "(INT LVTN <0.18 ABUT <90 REGION)"),
        ("EXT PA < 5 - 0.002 ABUT<90 SINGULAR REGION", "(EXT PA <4.998 ABUT <90 SINGULAR REGION)"),
        ("NOT RECTANGLE V1 == 0.09 BY == 0.09", "(NOT RECTANGLE V1 ==0.09 BY ==0.09)"),
        ("(NW1res INSIDE EDGE NW) NOT TOUCH EDGE SDN", "(NOT TOUCH EDGE (INSIDE EDGE NW1res NW) SDN)"),
        ("WITH TEXT M1 ?VDD? MET1text", "(WITH TEXT M1 MET1text ?VDD?)"),
        ("HOLES RDL inner", "(HOLES RDL INNER)"),
        # a lone layer in parentheses asks for its edges that violate nothing
        ("INT (X) (A INTERACT B) <= 0.3 ABUT<90", "(INT (PAREN X) (INTERACT A B) <=0.3 ABUT <90)"),
        ("INT (A AND B) < 0.1 REGION", "(INT (AND A B) <0.1 REGION)"),
    ],
)
def test_parse_expr_builds_the_expected_tree(text, tree):
    assert repr(parse_expr(text)) == tree


def test_statement_kinds():
    assert parse_statement("X = A AND B").kind == "assign"
    assert parse_statement("OUTLAYER A AND B").kind == "output"
    assert parse_statement("(A AND B) NOT INSIDE NODRC").kind == "output"
    assert parse_statement("OUTLAYER RDB AR_1.rep PO GATE").kind == "rdb"
    assert parse_statement("CONNECT M1 M2 BY V1").kind == "directive"


def test_good_sets_give_side_and_corner_distances():
    # (value, OPPOSITE): only sides without OPPOSITE measure around the corner
    assert Emitter.good_set([(0.0, False), (0.04, True), (0.0, False), (0.04, True)]) == (0.0, 0.04, 0.0)
    assert Emitter.good_set([(0.03, False), (0.03, False), (0.03, False), (0.03, True)]) == (0.03, 0.03, 0.03)
    assert Emitter.good_set([(0.01, True), (0.05, True), (0.01, True), (0.05, True)]) == (0.01, 0.05, 0.0)
    with pytest.raises(Untranslatable):
        Emitter.good_set([(0.01, True), (0.05, True), (0.02, True), (0.05, True)])


def test_unknown_syntax_is_an_error():
    with pytest.raises(SvrfSyntaxError):
        parse_expr("A FROBNICATE B")


@pytest.mark.skipif(not CALIBRE_DRC.is_file(), reason="foundry Calibre deck not in this checkout")
@pytest.mark.skipif(shutil.which("tclsh") is None, reason="tclsh expands the TVF deck")
def test_every_statement_of_the_calibre_decks_parses():
    drc, _ = load(CALIBRE_DRC)
    ant, _ = load(CALIBRE_ANT)
    # Default switches: total_metal 6, top_metal 1, T4V2_T4M2 1, IO 1833.
    assert len(drc.rules) == 711
    assert len(ant.rules) == 28


def test_ifdefs_keep_the_selected_branch():
    text = "#DEFINE IO 1833\n#IFDEF IO 1825\nA\n#ELSE\nB\n#ENDIF\n#IFNDEF X\nC\n#ENDIF\n"
    kept, defines = apply_ifdefs(text)
    assert kept.split() == ["B", "C"]
    assert defines == {"IO": "1833"}
    assert switch_values(text, "IO") == ["1825"]
    kept, defines = apply_ifdefs(text, {"IO": "1825"})
    assert kept.split() == ["A", "C"]
    assert defines == {"IO": "1825"}


def _variants(**texts: str):
    return {name: read_deck(text) for name, text in texts.items()}


def test_variants_merge_into_one_deck():
    decks = _variants(v33="A {\n X\n}\nB33 {\n X\n}\nC {\n X\n}\n", v25="A {\n X\n}\nB25 {\n X\n}\nC {\n X\n}\n")
    deck, only = merge_variants(decks, "v33")
    assert [r.name for r in deck.rules] == ["A", "B25", "B33", "C"]
    assert only == {"B25": ["v25"], "B33": ["v33"]}


@pytest.mark.parametrize("other", ["A {\n EXT X < 0.2\n}\n", "L = X NOT Y\nA {\n EXT X < 0.1\n}\n"])
def test_variants_that_change_a_shared_rule_or_layer_are_an_error(other):
    with pytest.raises(ValueError, match="variant b changes"):
        merge_variants(_variants(a="A {\n EXT X < 0.1\n}\n", b=other), "a")


def test_macro_calls_expand_with_their_arguments():
    deck = read_deck("DMACRO M A B V {\n X = A NOT B\n EXT X < V\n}\nR {\n CMACRO M P Q 0.2\n}\n")
    assert [repr(st.expr) for st in deck.rules[0].statements] == ["(NOT P Q)", "(EXT X <0.2)"]
