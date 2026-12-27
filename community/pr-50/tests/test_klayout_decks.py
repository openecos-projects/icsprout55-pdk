"""Smoke tests for open-source ICS55 KLayout DRC, density, antenna, filler, and sealring assets."""

import os
import re
import shutil
import subprocess
import sys
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

KIT_ROOT = Path(__file__).resolve().parent.parent
# The nearest enclosing tree with the cell libraries: this kit may sit below the PDK root.
PDK_ROOT = next((p for p in (KIT_ROOT, *KIT_ROOT.parents) if (p / "IP" / "STD_cell").is_dir()), KIT_ROOT)
KLAYOUT_DIR = KIT_ROOT / "pv" / "klayout"
DRC_DECK = KLAYOUT_DIR / "drc" / "ics55.drc"
DENSITY_DECK = KLAYOUT_DIR / "drc" / "ics55_density.drc"
ANTENNA_DECK = KLAYOUT_DIR / "drc" / "ics55_ant.drc"
RULES_JSON = KLAYOUT_DIR / "drc" / "ics55_rules.json"
FILLER_SCRIPT = KLAYOUT_DIR / "scripts" / "filler.rb"
SEALRING_SCRIPT = KLAYOUT_DIR / "scripts" / "sealring.py"
BONDPAD_LEF = KIT_ROOT / "IP" / "IO" / "lef" / "ics55_bondpad.lef"

STD_SVT_GDS = PDK_ROOT / "IP" / "STD_cell" / "ICsprout55_SC9T_BASIC_SVT" / "gds" / "ICsprout55_9TSVT_basic.gds"
IO_PAD_GDS = PDK_ROOT / "IP" / "IO" / "gds" / "IC055L_PAD_1P6M_5IM_T4M2.gds"


def _klayout_bin() -> str | None:
    env_bin = os.environ.get("KLAYOUT_BIN")
    if env_bin and Path(env_bin).is_file():
        return env_bin
    return shutil.which("klayout")


def _run_klayout(script: Path, rd_vars: dict[str, str]) -> subprocess.CompletedProcess[str]:
    klayout = _klayout_bin()
    if klayout is None:
        pytest.skip("klayout binary not found (set KLAYOUT_BIN or add klayout to PATH)")
    cmd = [klayout, "-b", "-r", str(script)]
    for key, val in rd_vars.items():
        cmd.extend(["-rd", f"{key}={val}"])
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert result.returncode == 0, (
        f"KLayout exited with {result.returncode}\n"
        f"CMD: {' '.join(cmd)}\n"
        f"STDOUT:\n{result.stdout}\n"
        f"STDERR:\n{result.stderr}"
    )
    return result


def _parse_lyrdb_items(lyrdb_path: Path) -> list[ET.Element]:
    assert lyrdb_path.is_file(), f"Missing .lyrdb report: {lyrdb_path}"
    tree = ET.parse(lyrdb_path)
    root = tree.getroot()
    assert root.tag == "report-database", f"Unexpected root tag: {root.tag}"
    items_node = root.find("items")
    if items_node is None:
        return []
    return list(items_node.findall("item"))


def test_assets_present_and_clean():
    expected_files = [
        DRC_DECK,
        DENSITY_DECK,
        ANTENNA_DECK,
        FILLER_SCRIPT,
        SEALRING_SCRIPT,
        KLAYOUT_DIR / "ics55.lyt",
        KLAYOUT_DIR / "ics55.lyp",
        KLAYOUT_DIR / "ics55.map",
        BONDPAD_LEF,
    ]
    forbidden_re = re.compile(r"icsprout55-openpdk|PROT\s+RANDKEY|confidential|proprietary", re.IGNORECASE)
    for path in expected_files:
        assert path.is_file(), f"Missing asset: {path}"
        content = path.read_text(encoding="utf-8")
        assert not forbidden_re.search(content), f"Forbidden marker found in {path}"


def test_bondpad_lef_matches_pad_gds():
    db = pytest.importorskip("klayout.db")
    lef_text = BONDPAD_LEF.read_text(encoding="utf-8")
    assert "MACRO PAD_P50_DUP_LINE_B" in lef_text
    assert "SIZE 30 BY 119.5 ;" in lef_text
    assert "MACRO PAD_P50_OSC_DUP_LINE" in lef_text
    assert "SIZE 60 BY 119.5 ;" in lef_text

    if not IO_PAD_GDS.is_file():
        pytest.skip(f"Release GDS not unpacked: {IO_PAD_GDS}")
    ly = db.Layout()
    ly.read(str(IO_PAD_GDS))
    assert ly.cell("PAD_P50_DUP_LINE_B") is not None
    assert ly.cell("PAD_P50_OSC_DUP_LINE") is not None


def _tapped_invx1_gds(tmp_path: Path) -> Path:
    """INVX1 with an abutting tap, flattened into TAPPED_INV, as placed in a row."""
    db = pytest.importorskip("klayout.db")
    if not STD_SVT_GDS.is_file():
        pytest.skip(f"Release GDS not unpacked: {STD_SVT_GDS}")
    ly = db.Layout()
    ly.read(str(STD_SVT_GDS))
    inv_cell = ly.cell("INVX1_9TSVT")
    tap_cell = ly.cell("TAPX1_9TSVT")
    assert inv_cell is not None and tap_cell is not None
    top = ly.create_cell("TAPPED_INV")
    top.insert(db.CellInstArray(inv_cell.cell_index(), db.Trans(0, 0)))
    top.insert(db.CellInstArray(tap_cell.cell_index(), db.Trans(round(0.6 / ly.dbu), 0)))
    top.flatten(True)
    gds_path = tmp_path / "tapped_inv.gds"
    options = db.SaveLayoutOptions()
    options.select_cell(top.cell_index())
    ly.write(str(gds_path), options)
    return gds_path


def test_drc_clean_on_tapped_invx1(tmp_path: Path):
    # A lone INVX1 has no well taps, which LU_S_2 and NW1_R_1 rightly flag.
    gds_path = _tapped_invx1_gds(tmp_path)
    report = tmp_path / "invx1_drc.lyrdb"
    _run_klayout(DRC_DECK, {"input": str(gds_path), "topcell": "TAPPED_INV", "report": str(report)})
    items = _parse_lyrdb_items(report)
    assert len(items) == 0, f"Expected 0 DRC violations on the tapped INVX1, got {len(items)}"


def test_antenna_clean_on_invx1(tmp_path: Path):
    if not STD_SVT_GDS.is_file():
        pytest.skip(f"Release GDS not unpacked: {STD_SVT_GDS}")
    report = tmp_path / "invx1_ant.lyrdb"
    _run_klayout(
        ANTENNA_DECK,
        {
            "input": str(STD_SVT_GDS),
            "topcell": "INVX1_9TSVT",
            "report": str(report),
        },
    )
    items = _parse_lyrdb_items(report)
    assert len(items) == 0, f"Expected 0 antenna violations on INVX1_9TSVT, got {len(items)}"


def test_filler_and_density_on_250um_frame(tmp_path: Path):
    db = pytest.importorskip("klayout.db")

    ly = db.Layout()
    ly.dbu = 0.001
    top = ly.create_cell("DENSITY_FRAME")
    frame_box = db.Box(0, 0, 250_000, 250_000)
    top.shapes(ly.layer(351, 12)).insert(frame_box)

    raw_gds = tmp_path / "frame_raw.gds"
    filled_gds = tmp_path / "frame_filled.gds"
    report = tmp_path / "frame_density.lyrdb"
    ly.write(str(raw_gds))

    _run_klayout(
        FILLER_SCRIPT,
        {
            "input": str(raw_gds),
            "output": str(filled_gds),
            "topcell": "DENSITY_FRAME",
        },
    )
    assert filled_gds.is_file() and filled_gds.stat().st_size > 0

    ly_filled = db.Layout()
    ly_filled.read(str(filled_gds))
    dm_cells = [c.name for c in ly_filled.each_cell() if c.name.endswith("_DM_FILL")]
    assert len(dm_cells) >= 6, f"Expected dummy fill cells, found: {dm_cells}"

    _run_klayout(DENSITY_DECK, {"input": str(filled_gds), "topcell": "DENSITY_FRAME", "report": str(report)})
    items = _parse_lyrdb_items(report)
    assert len(items) == 0, f"Expected 0 density violations after dummy fill, got {len(items)}"

    # The dummies themselves obey the foundry's dummy size and spacing rules.
    rules = json.loads(RULES_JSON.read_text(encoding="utf-8"))["rules"]
    dummy_rules = sorted(
        name
        for name, info in rules.items()
        if info["deck"] == DRC_DECK.name and re.match(r"(AADUM|PODUM|M\dDUM|T4M\dDUM)_", name)
    )
    assert len(dummy_rules) > 100
    dummy_report = tmp_path / "frame_dummy.lyrdb"
    _run_klayout(
        DRC_DECK,
        {
            "input": str(filled_gds),
            "topcell": "DENSITY_FRAME",
            "report": str(dummy_report),
            "rules": ",".join(dummy_rules),
        },
    )
    items = _parse_lyrdb_items(dummy_report)
    assert len(items) == 0, f"Expected 0 dummy rule violations after fill, got {len(items)}"


def test_sealring_on_300um_frame_passes_drc(tmp_path: Path):
    db = pytest.importorskip("klayout.db")

    ly = db.Layout()
    ly.dbu = 0.001
    top = ly.create_cell("SEALRING_TEST")
    top.shapes(ly.layer(351, 12)).insert(db.Box(0, 0, 300_000, 300_000))

    raw_gds = tmp_path / "sealring_raw.gds"
    out_gds = tmp_path / "sealring_out.gds"
    report = tmp_path / "sealring_drc.lyrdb"
    ly.write(str(raw_gds))

    res = subprocess.run(
        [
            sys.executable,
            str(SEALRING_SCRIPT),
            "--input",
            str(raw_gds),
            "--output",
            str(out_gds),
            "--die-width",
            "300.0",
            "--die-height",
            "300.0",
            "--top-cell",
            "SEALRING_TEST",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"sealring.py failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    assert out_gds.is_file()

    ly_out = db.Layout()
    ly_out.read(str(out_gds))
    sr_cell = ly_out.cell("ics55_sealring")
    assert sr_cell is not None, "Expected ics55_sealring cell in output GDS"
    sringblk_li = ly_out.find_layer(354, 13)
    assert sringblk_li is not None and not sr_cell.shapes(sringblk_li).is_empty(), (
        "Expected non-empty (354, 13) SRINGBLK in ics55_sealring"
    )

    _run_klayout(
        DRC_DECK,
        {
            "input": str(out_gds),
            "topcell": "SEALRING_TEST",
            "report": str(report),
        },
    )
    items = _parse_lyrdb_items(report)
    assert len(items) == 0, f"Expected 0 DRC violations on sealring frame, got {len(items)}"


def _drc_categories(tmp_path: Path, name: str, shapes, rd_vars: dict[str, str]) -> set[str]:
    """Run the DRC deck on a layout of ``(layer, datatype, box)`` shapes; return the rules hit."""
    db = pytest.importorskip("klayout.db")
    ly = db.Layout()
    ly.dbu = 0.001
    top = ly.create_cell("DUMMY_RULES")
    for layer, datatype, box in shapes:
        top.shapes(ly.layer(layer, datatype)).insert(db.Box(*box))
    gds = tmp_path / f"{name}.gds"
    report = tmp_path / f"{name}.lyrdb"
    ly.write(str(gds))
    _run_klayout(DRC_DECK, {"input": str(gds), "topcell": "DUMMY_RULES", "report": str(report), **rd_vars})
    names = set()
    for item in _parse_lyrdb_items(report):
        category = item.find("category")
        if category is not None and category.text:
            names.add(category.text.strip("'"))
    return names


@pytest.mark.parametrize(
    ("rule", "group", "shapes"),
    [
        # Active dummy 1 um from INDALL (rule: >= 2 um).
        ("AADUM_S_10", "feol", [(2, 2, (0, 0, 2000, 2000)), (302, 12, (3000, 0, 5000, 2000))]),
        # T4M2 dummy 1 um from FUSEALL (rule: >= 3 um).
        ("T4M2DUM_S_9", "beol", [(103, 2, (0, 0, 2000, 2000)), (292, 12, (3000, 0, 5000, 2000))]),
    ],
)
def test_dummy_fill_spacing_rules_fire_and_follow_their_group(tmp_path: Path, rule, group, shapes):
    assert rule in _drc_categories(tmp_path, f"{rule}_on", shapes, {})
    assert rule not in _drc_categories(tmp_path, f"{rule}_off", shapes, {group: "false"})


def test_offgrid_flag_follows_its_switch(tmp_path: Path):
    """Calibre's FLAG OFFGRID at RESOLUTION 1: vertices off the 1 nm grid."""
    db = pytest.importorskip("klayout.db")
    ly = db.Layout()
    ly.dbu = 0.0005
    top = ly.create_cell("GRID")
    top.shapes(ly.layer(81, 1)).insert(db.Box(0, 0, 1000, 1001))  # top edge at 500.5 nm
    gds = tmp_path / "grid.gds"
    ly.write(str(gds))
    for switch, expected in (("true", 2), ("false", 0)):
        report = tmp_path / f"grid_{switch}.lyrdb"
        _run_klayout(DRC_DECK, {"input": str(gds), "report": str(report), "rules": "OFFGRID", "offgrid": switch})
        assert len(_parse_lyrdb_items(report)) == expected, f"offgrid={switch}"


# A block with a pin on its die edge: CHIPBLK (351;12) abuts the MET1, so CHIPEDGE_EN_1 fires.
_EDGE_PIN = [(81, 1, (0, 0, 2000, 2000)), (351, 12, (-10000, -10000, 2000, 2000))]


@pytest.mark.parametrize(
    ("chip_level", "marker", "expected"),
    [
        ("on", None, True),
        ("off", (354, 13), False),
        ("auto", None, False),
        ("auto", (354, 13), True),  # SRINGBLK as the deck reads it
        ("auto", (354, 12), True),  # SRINGBLK datatype of the DRM layer table
        (None, None, True),  # default: on
    ],
)
def test_chip_level_rules_follow_their_switch(tmp_path: Path, chip_level, marker, expected):
    shapes = _EDGE_PIN + ([(*marker, (5000, 5000, 6000, 6000))] if marker else [])
    rd_vars = {"rules": "CHIPEDGE_EN_1", **({"chip_level": chip_level} if chip_level else {})}
    name = f"chip_level_{chip_level}_{marker[1] if marker else 'none'}"
    assert ("CHIPEDGE_EN_1" in _drc_categories(tmp_path, name, shapes, rd_vars)) == expected


def test_chip_level_logs_its_mode_and_rejects_unknown_values(tmp_path: Path):
    db = pytest.importorskip("klayout.db")
    ly = db.Layout()
    ly.dbu = 0.001
    top = ly.create_cell("BLOCK")
    for layer, datatype, box in _EDGE_PIN:
        top.shapes(ly.layer(layer, datatype)).insert(db.Box(*box))
    gds = tmp_path / "block.gds"
    ly.write(str(gds))
    rd_vars = {"input": str(gds), "report": str(tmp_path / "block.lyrdb"), "rules": "CHIPEDGE_EN_1"}
    res = _run_klayout(DRC_DECK, {**rd_vars, "chip_level": "auto"})
    log = res.stdout + res.stderr
    assert "chip_level=auto: seal ring marker SRINGBLK not found" in log
    assert "chip_level=auto: 1 chip-level rules skipped" in log
    # the count follows rules= and the groups: CHIPEDGE_EN_1 is feol, the SRCK_* rules are beol
    res = _run_klayout(DRC_DECK, {**rd_vars, "rules": "CHIPEDGE_EN_1,SRCK_3_M1,SRCK_4_M1", "feol": "false",
                                  "chip_level": "off"})
    assert "chip_level=off: 2 chip-level rules skipped" in res.stdout + res.stderr
    cmd = [_klayout_bin(), "-b", "-r", str(DRC_DECK)]
    for key, val in {**rd_vars, "chip_level": "maybe"}.items():
        cmd.extend(["-rd", f"{key}={val}"])
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert res.returncode != 0
    assert "chip_level must be on, off or auto (got 'maybe')" in res.stdout + res.stderr


def _thick_gate_mos(length: int, *markers: tuple[int, int], native: bool = False):
    """A thick-gate (TGOX) NMOS with this gate length in nm."""
    area = (-1000, -1000, length + 1000, 3000)
    shapes = [(2, 1, (-500, 0, length + 500, 2000)), (41, 1, (0, -300, length, 2300)), (52, 1, area), (28, 1, area)]
    return shapes + [(*m, area) for m in markers] + ([(261, 12, area)] if native else [])


_IO_RULES = "PO_W_2c,PO_W_2d,PO_W_2e,PO_W_2f,PSUB_W_3c,PSUB_W_3d"


@pytest.mark.parametrize(
    ("name", "shapes", "at_1833", "at_1825"),
    [
        ("mos_300", _thick_gate_mos(300), {"PO_W_2d"}, set()),
        ("mos_270", _thick_gate_mos(270), {"PO_W_2d"}, {"PO_W_2c"}),
        ("mos_400", _thick_gate_mos(400), set(), set()),
        ("overdrive_450", _thick_gate_mos(450, (154, 12)), set(), {"PO_W_2f"}),
        ("native_900", _thick_gate_mos(900, native=True), {"PSUB_W_3d"}, {"PSUB_W_3c"}),
    ],
)
def test_thick_gate_rules_follow_the_io_option(tmp_path: Path, name, shapes, at_1833, at_1825):
    for io, expected in ((None, at_1833), ("1833", at_1833), ("1825", at_1825)):
        rd_vars = {"rules": _IO_RULES, **({"IO": io} if io else {})}
        assert _drc_categories(tmp_path, f"{name}_{io}", shapes, rd_vars) == expected, f"IO={io}"


def test_io_option_rejects_unknown_values(tmp_path: Path):
    db = pytest.importorskip("klayout.db")
    klayout = _klayout_bin()
    if klayout is None:
        pytest.skip("klayout binary not found (set KLAYOUT_BIN or add klayout to PATH)")
    ly = db.Layout()
    ly.create_cell("TOP")
    gds = tmp_path / "top.gds"
    ly.write(str(gds))
    cmd = [klayout, "-b", "-r", str(DRC_DECK), "-rd", f"input={gds}", "-rd", f"report={tmp_path / 'top.lyrdb'}"]
    res = subprocess.run([*cmd, "-rd", "IO=2.5"], capture_output=True, text=True, check=False)
    assert res.returncode != 0
    assert "IO must be 1833 or 1825 (got '2.5')" in res.stdout + res.stderr
