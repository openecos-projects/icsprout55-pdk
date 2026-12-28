"""Load the foundry Calibre decks as SVRF with their default options."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from .deck import Deck, merge_variants, read_deck
from .ifdef import apply_ifdefs, switch_values

TOOLS = Path(__file__).resolve().parent.parent
DRC_DECK = "pv/DRC/ICsprout_CalDRC_55LLULP1233_REV1_0_OS.drc"
ANT_DECK = "pv/DRC/ICsprout_CalDRC_55LLULP1233_REV1_0_OS.ant"
# The nearest enclosing tree with the foundry decks: this kit may sit below the PDK root.
PDK_ROOT = next((p for p in TOOLS.parents if (p / DRC_DECK).is_file()), TOOLS.parents[2])
CALIBRE_DRC = PDK_ROOT / DRC_DECK
CALIBRE_ANT = PDK_ROOT / ANT_DECK


def expand_tvf(path: Path) -> str:
    """Run the TVF (Tcl) deck through tvf_expand.tcl; SVRF decks pass as is."""
    text = path.read_text(errors="replace")
    if not text.lstrip().startswith("#!"):
        return text
    tclsh = shutil.which("tclsh")
    if tclsh is None:
        raise RuntimeError("tclsh is needed to expand the TVF deck")
    done = subprocess.run([tclsh, str(TOOLS / "tvf_expand.tcl"), str(path)],
                          capture_output=True, text=True, check=True)
    return done.stdout


def load(path: Path) -> tuple[Deck, dict[str, str]]:
    svrf, defines = apply_ifdefs(expand_tvf(path))
    return read_deck(svrf), defines


def load_variants(path: Path, switch: str) -> tuple[Deck, dict[str, str], dict[str, list[str]]]:
    """The deck with the rules of every value of ``switch``, the default options, and the
    values of each rule that depends on the switch."""
    text = expand_tvf(path)
    svrf, defines = apply_ifdefs(text)
    decks = {defines[switch]: read_deck(svrf)}
    for value in switch_values(text, switch):
        if value not in decks:
            decks[value] = read_deck(apply_ifdefs(text, {switch: value})[0])
    deck, only = merge_variants(decks, defines[switch])
    return deck, defines, only
