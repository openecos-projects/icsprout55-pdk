"""Smoke tests for open-source ICS55 KLayout DRC, density, antenna, LVS, filler, and sealring assets."""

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
LVS_DECK = KLAYOUT_DIR / "lvs" / "ics55.lvs"
RULES_JSON = KLAYOUT_DIR / "drc" / "ics55_rules.json"
FILLER_SCRIPT = KLAYOUT_DIR / "scripts" / "filler.rb"
SEALRING_SCRIPT = KLAYOUT_DIR / "scripts" / "sealring.py"
BONDPAD_LEF = KIT_ROOT / "IP" / "IO" / "lef" / "ics55_bondpad.lef"

STD_SVT_GDS = PDK_ROOT / "IP" / "STD_cell" / "ICsprout55_SC9T_BASIC_SVT" / "gds" / "ICsprout55_9TSVT_basic.gds"
STD_SVT_CDL = PDK_ROOT / "IP" / "STD_cell" / "ICsprout55_SC9T_BASIC_SVT" / "cdl" / "ICsprout55_9TSVT_basic.cdl"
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
        LVS_DECK,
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


def test_lvs_match_on_tapped_invx1(tmp_path: Path):
    db = pytest.importorskip("klayout.db")
    gds_path = _tapped_invx1_gds(tmp_path)
    top_name = "TAPPED_INV"

    spice_path = tmp_path / "tapped_inv.spice"
    spice_path.write_text(
        f'.INCLUDE "{STD_SVT_CDL}"\n'
        f".SUBCKT {top_name} A Y VDD VSS\n"
        f"X0 A VDD VSS Y VDD VSS INVX1_9TSVT\n"
        f".ENDS\n",
        encoding="utf-8",
    )

    report = tmp_path / "tapped_inv.lvsdb"
    extracted = tmp_path / "tapped_inv_extracted.cir"
    _run_klayout(
        LVS_DECK,
        {
            "input": str(gds_path),
            "topcell": top_name,
            "schematic": str(spice_path),
            "report": str(report),
            "target_netlist": str(extracted),
        },
    )
    assert report.is_file()
    assert extracted.is_file() and extracted.stat().st_size > 0

    lvs = db.LayoutVsSchematic()
    lvs.read(str(report))
    xref = lvs.xref()
    assert xref is not None
    pairs = list(xref.each_circuit_pair())
    assert len(pairs) > 0
    assert all(p.status() == db.NetlistCrossReference.Match for p in pairs), (
        f"LVS mismatch: {[(p.first().name if p.first() else None, p.status()) for p in pairs]}"
    )



@pytest.mark.parametrize("blackbox", [False, True])
@pytest.mark.parametrize(
    ("cell_name", "pins"),
    [
        # Both NMOS stacks and the PMOS stack are drawn as two half-width stacks.
        ("AOI22X2_9TSVT", "A0 A1 B0 B1"),
        # The split PMOS stack ends on VDD, which no other device touches.
        ("AOI211X2_9TSVT", "A0 A1 B0 C0"),
    ],
)
def test_split_gate_cells_match_and_blackbox_cells_compares_by_pins(
    tmp_path: Path, cell_name: str, pins: str, blackbox: bool
):
    """Split-gate cells match their CDL at transistor level, and black-boxed by their pins."""
    db = pytest.importorskip("klayout.db")
    if not STD_SVT_GDS.is_file():
        pytest.skip(f"Release GDS not unpacked: {STD_SVT_GDS}")

    ly = db.Layout()
    ly.read(str(STD_SVT_GDS))
    cell = ly.cell(cell_name)
    tap = ly.cell("TAPX1_9TSVT")
    assert cell is not None and tap is not None
    top = ly.create_cell("TOP")
    top.insert(db.CellInstArray(cell.cell_index(), db.Trans(0, 0)))
    # The abutting tap ties the wells to the rails, as in a placed design.
    top.insert(db.CellInstArray(tap.cell_index(), db.Trans(cell.bbox().width(), 0)))
    # Top-level copies of the cell's M1 pin texts make those nets pins of the
    # cell, as routing to them would.
    m1_text = ly.layer(81, 6)
    labelled: set[str] = set()
    for shape in cell.shapes(m1_text).each():
        if shape.is_text() and shape.text.string not in labelled:
            labelled.add(shape.text.string)
            top.shapes(m1_text).insert(db.Text(shape.text.string, shape.text.x, shape.text.y))
    gds_path = tmp_path / "top.gds"
    options = db.SaveLayoutOptions()
    options.select_cell(top.cell_index())
    ly.write(str(gds_path), options)

    spice_path = tmp_path / "top.spice"
    spice_path.write_text(
        f'.INCLUDE "{STD_SVT_CDL}"\n'
        f".SUBCKT TOP {pins} Y VDD VSS\n"
        f"X0 {pins} VDD VSS Y VDD VSS {cell_name}\n"
        ".ENDS\n",
        encoding="utf-8",
    )
    report = tmp_path / "top.lvsdb"
    rd_vars = {
        "input": str(gds_path),
        "topcell": "TOP",
        "schematic": str(spice_path),
        "report": str(report),
    }
    if blackbox:
        rd_vars["blackbox_cells"] = f" {cell_name} ,"
    _run_klayout(LVS_DECK, rd_vars)

    lvs = db.LayoutVsSchematic()
    lvs.read(str(report))
    xref = lvs.xref()
    assert xref is not None
    status = {
        pair.first().name: pair.status()
        for pair in xref.each_circuit_pair()
        if pair.first() is not None
    }
    assert status[cell_name] == db.NetlistCrossReference.Match
    devices = list(lvs.netlist().circuit_by_name(cell_name).each_device())
    assert (len(devices) == 0) == blackbox


@pytest.mark.parametrize("swapped", [False, True])
def test_swapped_ports_do_not_match(tmp_path: Path, swapped: bool):
    """A0 and A1 of an AOI21 are alike but for their place in the stack: only the port names tell a swap."""
    db = pytest.importorskip("klayout.db")
    if not STD_SVT_GDS.is_file():
        pytest.skip(f"Release GDS not unpacked: {STD_SVT_GDS}")

    ly = db.Layout()
    ly.read(str(STD_SVT_GDS))
    cell = ly.cell("AOI21X1_9TSVT")
    tap = ly.cell("TAPX1_9TSVT")
    top = ly.create_cell("TOP")
    outline = ly.layer(351, 12)
    top.insert(db.CellInstArray(cell.cell_index(), db.Trans(0, 0)))
    top.insert(db.CellInstArray(tap.cell_index(), db.Trans(cell.bbox(outline).width(), 0)))
    ports = {"A0": "in[0]", "A1": "in[1]", "B0": "b", "Y": "Y", "VDD": "VDD", "VSS": "VSS"}
    m1_text = ly.layer(81, 6)
    for shape in list(cell.shapes(m1_text).each()):
        if shape.is_text() and shape.text.string in ports:
            name = ports.pop(shape.text.string)
            top.shapes(m1_text).insert(db.Text(name, shape.text.x, shape.text.y))
    assert not ports, f"no M1 text for {ports}"
    gds_path = tmp_path / "top.gds"
    options = db.SaveLayoutOptions()
    options.select_cell(top.cell_index())
    ly.write(str(gds_path), options)

    a0, a1 = ("in[1]", "in[0]") if swapped else ("in[0]", "in[1]")
    spice_path = tmp_path / "top.spice"
    spice_path.write_text(
        f'.INCLUDE "{STD_SVT_CDL}"\n'
        ".SUBCKT TOP in[0] in[1] b Y VDD VSS\n"
        f"X0 {a0} {a1} b VDD VSS Y VDD VSS AOI21X1_9TSVT\n"
        ".ENDS\n",
        encoding="utf-8",
    )
    report = tmp_path / "top.lvsdb"
    _run_klayout(
        LVS_DECK,
        {"input": str(gds_path), "topcell": "TOP", "schematic": str(spice_path), "report": str(report)},
    )
    lvs = db.LayoutVsSchematic()
    lvs.read(str(report))
    status = [p.status() for p in lvs.xref().each_circuit_pair()]
    assert all(s == db.NetlistCrossReference.Match for s in status) != swapped


@pytest.mark.parametrize("marker_ext", [0, 200])
def test_diffusion_resistor_is_measured_under_sab(tmp_path: Path, marker_ext: int):
    """The resistor marker extends 0.2 um past SAB (AAres_EX_1); the body is the part under SAB."""
    db = pytest.importorskip("klayout.db")
    ly = db.Layout()
    ly.dbu = 0.001
    top = ly.create_cell("TOP")
    boxes = {
        (2, 1): [(-360, 0, 2360, 500)],
        (2, 4): [(-marker_ext, -220, 2000 + marker_ext, 720)],
        (71, 1): [(0, -220, 2000, 720)],
        (52, 1): [(-540, -200, 2540, 700)],
        (72, 1): [(-300, 200, -210, 290), (2210, 200, 2300, 290)],
        (81, 1): [(-355, 45, -155, 455), (2155, 45, 2355, 455)],
    }
    for (layer, datatype), shapes in boxes.items():
        for box in shapes:
            top.shapes(ly.layer(layer, datatype)).insert(db.Box(*box))
    gds_path = tmp_path / "res.gds"
    ly.write(str(gds_path))

    netlist = tmp_path / "res.cir"
    _run_klayout(
        LVS_DECK,
        {
            "input": str(gds_path),
            "topcell": "TOP",
            "report": str(tmp_path / "res.lvsdb"),
            "target_netlist": str(netlist),
        },
    )
    devices = [ln.split() for ln in netlist.read_text(encoding="utf-8").splitlines() if ln.startswith("R")]
    assert len(devices) == 1, devices
    assert devices[0][4] == "re_ndif_sab_2t"
    assert float(devices[0][3]) == pytest.approx(118.0 * 2.0 / 0.5)


@pytest.mark.parametrize("strapped", [False, True])
def test_rail_joined_only_by_the_substrate_is_reported(tmp_path: Path, strapped: bool):
    """Two tapped rows share the substrate; without a metal strap their VSS rails are open."""
    db = pytest.importorskip("klayout.db")
    if not STD_SVT_GDS.is_file():
        pytest.skip(f"Release GDS not unpacked: {STD_SVT_GDS}")

    ly = db.Layout()
    ly.read(str(STD_SVT_GDS))
    tap = ly.cell("TAPX1_9TSVT")
    top = ly.create_cell("TOP")
    for y in (0, 6000):
        top.insert(db.CellInstArray(tap.cell_index(), db.Trans(0, y)))
        if strapped:
            top.shapes(ly.layer(81, 1)).insert(db.Box(-300, y - 60, 20, y + 60))
    if strapped:
        top.shapes(ly.layer(81, 1)).insert(db.Box(-300, -60, -200, 6060))
    gds_path = tmp_path / "top.gds"
    options = db.SaveLayoutOptions()
    options.select_cell(top.cell_index())
    ly.write(str(gds_path), options)

    result = _run_klayout(
        LVS_DECK,
        {"input": str(gds_path), "topcell": "TOP", "report": str(tmp_path / "top.lvsdb")},
    )
    assert ("WARNING: soft connection in cell TOP" in result.stdout) != strapped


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
