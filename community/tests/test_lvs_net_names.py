"""Net names through the KLayout LVS deck (tech/klayout/tech/ics55.lvs).

A chain of three INVX1_9TSVT (a -> n1 -> n2 -> y), built from the release GDS. The CDL reader of
the deck strips CDL annotations ($X=.. $Y=.., $[model], $SUB=..), but only whole tokens: a "$"
inside a net name (ctrl$a_reg_en_0_, as synthesis writes them) stays, so two nets that differ
only after the "$" stay two nets. In flat run mode only the top cell's texts name nets (TEXT
DEPTH 0), so the layout port names pair with the schematic ones.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parent.parent
PDK_ROOT = KIT_ROOT.parent
LVS_DECK = KIT_ROOT / "tech" / "klayout" / "tech" / "ics55.lvs"
STD_SVT_GDS = PDK_ROOT / "IP" / "STD_cell" / "ICsprout55_SC9T_BASIC_SVT" / "gds" / "ICsprout55_9TSVT_basic.gds"
INV, CAP, TAP = "INVX1_9TSVT", "FILLCAP4_9TSVT", "TAPX1_9TSVT"
LIB_CDL = f"""\
.SUBCKT {INV} A VDD VSS Y VNW VPW
MNM0 Y A VSS VPW nm1p2_svt_lp W=470e-9 L=60e-9 MR=1
MPM0 Y A VDD VNW pm1p2_svt_lp W=590e-9 L=60e-9 MR=1
.ENDS
.SUBCKT {CAP} VDD VSS VNW VPW
MPM0 net4 net5 VDD VNW pm1p2_svt_lp W=590e-9 L=60e-9 MR=1
MNM0 net5 net4 VSS VPW nm1p2_svt_lp W=470e-9 L=60e-9 MR=1
.ENDS
.SUBCKT {TAP} VDD VSS VNW VPW
.ENDS
"""
ANN = f" $X=1.5 $Y=-0.2 $D=12 $[{INV}] $SUB=VSS $cmt"


def _klayout_bin():
    env_bin = os.environ.get("KLAYOUT_BIN")
    if env_bin and Path(env_bin).is_file():
        return env_bin
    return shutil.which("klayout")


def _chain_gds(tmp_path: Path, labels: tuple[str, str] | None) -> Path:
    """TOP: the chain, TOP_short: X2 input shorted to its output; labels: texts on n1 / n2."""
    db = pytest.importorskip("klayout.db")
    if not STD_SVT_GDS.is_file():
        pytest.skip(f"Release GDS not unpacked: {STD_SVT_GDS}")
    ly = db.Layout()
    ly.read(str(STD_SVT_GDS))
    keep = [ly.cell(c).cell_index() for c in (INV, CAP, TAP)]
    inv, cap, tap = keep
    m1, m1t = ly.layer(81, 1), ly.layer(81, 6)
    tops = []
    for name in ("TOP", "TOP_short"):
        top = ly.create_cell(name)
        tops.append(top.cell_index())
        for x in (0, 600, 1200):
            top.insert(db.CellInstArray(inv, db.Trans(x, 0)))
        top.insert(db.CellInstArray(cap, db.Trans(1800, 0)))
        top.insert(db.CellInstArray(tap, db.Trans(2600, 0)))
        for box in ((480, 760, 720, 840), (1080, 760, 1320, 840)):
            top.shapes(m1).insert(db.Box(*box))
        if name == "TOP_short":
            top.shapes(m1).insert(db.Box(700, 750, 1100, 850))
        texts = [("a", 100, 800), ("y", 1700, 800), ("VDD", 100, 1800), ("VSS", 100, 0)]
        if labels:
            texts += [(labels[0], 600, 800), (labels[1], 1200, 800)]
        for text, x, y in texts:
            top.shapes(m1t).insert(db.Text(text, x, y))
    for c in list(ly.each_cell_top_down()):
        if ly.is_valid_cell_index(c) and c not in tops and not any(
                c == k or c in ly.cell(k).called_cells() for k in keep):
            ly.prune_cell(c, 0)
    gds = tmp_path / "chain.gds"
    ly.write(str(gds))
    return gds


def _cdl(path: Path, top: str, n1: str, n2: str, ports: bool, ann: str) -> Path:
    hdr = "a y VDD VSS" + (f" {n1} {n2}" if ports else "")
    path.write_text(LIB_CDL + f".SUBCKT {top} {hdr}\n"
                    f"X1 a VDD VSS {n1} VDD VSS {INV}{ann}\n"
                    f"X2 {n1} VDD VSS {n2} VDD VSS {INV}{ann}\n"
                    f"X3 {n2} VDD VSS y VDD VSS {INV}{ann}\n"
                    f"XC VDD VSS VDD VSS {CAP}\nXT VDD VSS VDD VSS {TAP}\n.ENDS\n")
    return path


def _lvs(tmp_path: Path, gds: Path, top: str, cdl: Path, **rd) -> bool:
    klayout = _klayout_bin()
    if klayout is None:
        pytest.skip("klayout binary not found (set KLAYOUT_BIN or add klayout to PATH)")
    cmd = [klayout, "-b", "-r", str(LVS_DECK)]
    for key, val in {"input": gds, "topcell": top, "schematic": cdl,
                     "report": tmp_path / f"{top}_{cdl.stem}.lvsdb", **rd}.items():
        cmd += ["-rd", f"{key}={val}"]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    log = res.stdout + res.stderr
    assert res.returncode == 0, log
    assert "Congratulations! Netlists match" in log or "Netlists don't match" in log, log
    return "Congratulations! Netlists match" in log


MODES = [{"run_mode": "deep"}, {"run_mode": "flat"},
         {"run_mode": "deep", "blackbox_cells": f"{INV} {CAP} {TAP}"}]


@pytest.mark.parametrize("rd", MODES, ids=["deep", "flat", "blackbox"])
@pytest.mark.parametrize("ann", ["", ANN], ids=["plain", "annotated"])
def test_dollar_inside_net_names_keeps_nets_apart(tmp_path: Path, rd, ann):
    gds = _chain_gds(tmp_path, None)
    n1, n2 = "ctrl$a_reg_en_0_", "ctrl$b_reg_en_0_"
    assert _lvs(tmp_path, gds, "TOP", _cdl(tmp_path / "ok.cdl", "TOP", n1, n2, False, ann), **rd)
    # the same short in the layout is not hidden by the names
    assert not _lvs(tmp_path, gds, "TOP_short", _cdl(tmp_path / "short.cdl", "TOP_short", n1, n2, False, ann), **rd)


@pytest.mark.parametrize("rd", MODES, ids=["deep", "flat", "blackbox"])
def test_labelled_ports_pair_by_name(tmp_path: Path, rd):
    n1, n2 = "x$y", "xy"
    gds = _chain_gds(tmp_path, (n1, n2))
    assert _lvs(tmp_path, gds, "TOP", _cdl(tmp_path / "ok.cdl", "TOP", n1, n2, True, ""), **rd)
    assert not _lvs(tmp_path, gds, "TOP", _cdl(tmp_path / "swap.cdl", "TOP", n2, n1, True, ""), **rd)
    assert not _lvs(tmp_path, gds, "TOP_short", _cdl(tmp_path / "short.cdl", "TOP_short", n1, n2, True, ""), **rd)


def test_names_differing_in_case_only_are_refused(tmp_path: Path):
    # the runset compares case-sensitive (CASE_SENSITIVITY TRUE); KLayout's SPICE reader would
    # join xa and XA into one net, so the deck reports the schematic instead of a match
    gds = _chain_gds(tmp_path, None)
    cdl = _cdl(tmp_path / "case.cdl", "TOP_short", "xa", "XA", False, "")
    assert not _lvs(tmp_path, gds, "TOP_short", cdl, run_mode="deep")
    assert _lvs(tmp_path, gds, "TOP_short", cdl, run_mode="deep", CASE_SENSITIVITY="FALSE")
