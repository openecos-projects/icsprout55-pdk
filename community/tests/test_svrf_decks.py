"""The generated KLayout decks are up to date and port every Calibre rule.

pv/klayout/tools/svrf2klayout.py writes the decks and ics55_rules.json from
the foundry Calibre decks; these tests fail when either side changes without
regenerating, or when a Calibre rule is missing from the KLayout decks.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

PDK_ROOT = Path(__file__).resolve().parent.parent
TOOLS = PDK_ROOT / "pv" / "klayout" / "tools"
DRC_DIR = PDK_ROOT / "pv" / "klayout" / "preview"
SCOREBOARD = DRC_DIR / "ics55_rules.json"
sys.path.insert(0, str(TOOLS))

from svrf.source import CALIBRE_ANT, CALIBRE_DRC, load, load_variants  # noqa: E402

needs_tclsh = pytest.mark.skipif(shutil.which("tclsh") is None, reason="tclsh expands the TVF deck")


def _scoreboard() -> dict[str, dict[str, str]]:
    return json.loads(SCOREBOARD.read_text())["rules"]


@needs_tclsh
def test_generated_decks_match_the_calibre_decks():
    run = subprocess.run([sys.executable, str(TOOLS / "svrf2klayout.py"), "--check"],
                         capture_output=True, text=True, check=False)
    assert run.returncode == 0, f"regenerate with pv/klayout/tools/svrf2klayout.py\n{run.stderr}"


@needs_tclsh
def test_scoreboard_lists_every_calibre_rule():
    drc, _, _ = load_variants(CALIBRE_DRC, "IO")
    ant, _ = load(CALIBRE_ANT)
    assert set(_scoreboard()) == {r.name for r in drc.rules} | {r.name for r in ant.rules}


def test_every_calibre_rule_is_in_its_klayout_deck():
    rules = _scoreboard()
    # 711 DRC rules at the default switches, 4 more for IO 1825, 28 antenna rules
    assert len(rules) == 743
    assert sum("IO" in v and "1833" not in v["IO"] for v in rules.values()) == 4
    assert {n: v["status"] for n, v in rules.items() if v["status"] != "generated"} == {}
    for deck in sorted({v["deck"] for v in rules.values()}):
        emitted = re.findall(r'^rule\("([^"]+)", :(?:feol|beol)\) do$', (DRC_DIR / deck).read_text(), re.M)
        assert sorted(emitted) == sorted(n for n, v in rules.items() if v["deck"] == deck), deck
