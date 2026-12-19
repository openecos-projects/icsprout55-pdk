"""Load the foundry Calibre decks as SVRF with their default options."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from .deck import Deck, read_deck
from .ifdef import apply_ifdefs

TOOLS = Path(__file__).resolve().parent.parent
PDK_ROOT = TOOLS.parent.parent.parent
CALIBRE_DRC = PDK_ROOT / "pv/DRC/ICsprout_CalDRC_55LLULP1233_REV1_0_OS.drc"
CALIBRE_ANT = PDK_ROOT / "pv/DRC/ICsprout_CalDRC_55LLULP1233_REV1_0_OS.ant"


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
