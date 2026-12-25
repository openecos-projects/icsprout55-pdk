# Copyright 2026 Ckristian Duran
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""LibreLane plugin for the ICS55 (icsprout55) PDK.

LibreLane discovers every importable module named ``librelane_plugin_*``, so
adding ``$PDK_ROOT/$PDK/libs.tech/librelane`` to ``PYTHONPATH`` is enough.

Steps:
  ICS55.KLayoutLVS  KLayout LVS with the PDK runset (KLAYOUT_LVS_SCRIPT).
                    LibreLane's KLayout.LVS only runs for the IHP PDKs; the
                    invocation itself is PDK independent (GDS + the design CDL
                    merged with CELL_CDLS / EXTRA_CDLS / PAD_CDLS, options from
                    KLAYOUT_LVS_OPTIONS), so this step reuses it as is.

Use it in place of Netgen.LVS, after OpenROAD.WriteCDL:
  meta:
    substituting_steps:
      "-Netgen.LVS": OpenROAD.WriteCDL
      Netgen.LVS: ICS55.KLayoutLVS

or next to it (Magic extraction + Netgen LVS, then KLayout LVS, one Checker.LVS):
  meta:
    substituting_steps:
      "-Netgen.LVS": OpenROAD.WriteCDL
      "+Netgen.LVS": ICS55.KLayoutLVS

The step adds its error count to a design__lvs_error__count that an earlier LVS
step (Netgen) left in the state, so Checker.LVS fails if either run fails; its
own result is also kept as design__lvs_error__count__klayout. An existing SPICE
view (the Magic extraction) is not replaced by the KLayout netlist.

  ICS55.TapEndcapInsertion  OpenROAD.TapEndcapInsertion plus boundary rows: the
                    top and bottom row of every row block are filled with
                    ENDCAP_HORIZONTAL_CELLS (OpenROAD place_endcaps
                    -endcap_horizontal), ENDCAP_CELL goes to both ends of the
                    other rows, then the well taps. The 7-track cells need it:
                    NP / PP extend past the cell top / bottom and are only
                    complete with a row across (NP_EN_3 / PP_EN_3 on a cell in
                    the outer rows). Without ENDCAP_HORIZONTAL_CELLS it is
                    OpenROAD.TapEndcapInsertion unchanged.

  meta:
    substituting_steps:
      OpenROAD.TapEndcapInsertion: ICS55.TapEndcapInsertion

  ICS55.ScanInsertion  Scan chain insertion (OpenROAD DFT): every flip-flop becomes
                    the scan version of the same cell and the chains are
                    stitched, with new ports for scan enable / in / out (one
                    chain per clock edge unless set otherwise; OpenROAD may use
                    an existing output port as a chain's scan out). Put it right
                    after the floorplan, so the new ports are placed with the
                    others (list them in FP_PIN_ORDER_CFG if the design has one).
                    The chain order is not placement aware. scan_replace alone
                    swaps the asynchronous set flop DFFSNQ for the synchronous
                    set SDFFKSNQ (scripts/scan_replace.tcl corrects it).

  meta:
    substituting_steps:
      "+OpenROAD.Floorplan": ICS55.ScanInsertion

  ICS55.FillInsertion  OpenROAD.FillInsertion with routing aware decaps.
                    OpenROAD filler_placement runs after detailed routing and
                    does not look at the routing, so decaps with internal MET1
                    short to the routed MET1 in the gaps. This step places
                    ICS55_DECAP_CELLS (and DECAP_CELLS, if a design sets it)
                    widest first only where none of the decap's MET1 comes within
                    ICS55_DECAP_MET1_MARGIN of routed MET1 (wires, vias, patches,
                    PDN vias), checks the result with the detailed router's DRC
                    engine (drt::check_drc), removes every decap at a new marker
                    and retries narrower ones there until a round adds nothing,
                    then fills the rest with FILL_CELLS. The PDK keeps
                    DECAP_CELLS empty, so the upstream step never inserts decaps.
                    Optional per library: ICS55_DECAP_EDGE_KEEPOUT (row above /
                    below must hold fillers only across the given x range, for
                    decaps whose layout is not clean against any vertical
                    neighbour) and ICS55_DECAP_DENSITY_LAYERS (no decap where it
                    would bring a window of the row area below the AA / PO
                    density minimum, layer areas per cell from CELL_GDS).
                    Metrics: design__instance__count__decap,
                    design__instance__area__decap / __filler (um^2).

  meta:
    substituting_steps:
      OpenROAD.FillInsertion: ICS55.FillInsertion

  ICS55.SpiceExtraction  Magic.SpiceExtraction for the ICS55 views. With
                    MAGIC_EXT_USE_GDS (transistor level LVS) the GDS is first
                    copied into the layer numbering of ics55.tech (magic_gds.py:
                    Magic cannot read the marker layers above GDS layer 255, so
                    it stops on the cell boundary 351/12 and never sees the
                    VNW / VPW labels), the cells matching ICS55_MAGIC_FLATGLOB are
                    flattened while reading (ics55io: implants drawn in the
                    parent cell), and the extracted netlist gets the split gate
                    reduction and the ICS55_EXT_TIE_PINS ties of the netgen
                    reference views (ext_netlist.py). With the default abstract
                    extraction it is Magic.SpiceExtraction unchanged.

  meta:
    substituting_steps:
      Magic.SpiceExtraction: ICS55.SpiceExtraction

  ICS55.MagicDRC    Magic.DRC with every DRC style of ics55.tech: the translated
                    Calibre rules need more derived layers than one Magic CIF
                    style holds (255), so they are split over drc(full),
                    drc(full2), ... (scripts/ics55_drc_all.tcl runs them all and
                    merges the markers). The GDS is read in the ics55.tech layer
                    numbering (NODRC, PSUB, HRPBLK ... above 255) and the Calibre
                    rule exemptions (NOT INSIDE NODRC ...) are applied from the
                    GDS (magic_drc.py). Report and metric as Magic.DRC.

  meta:
    substituting_steps:
      Magic.DRC: ICS55.MagicDRC
"""

import json
import os
from decimal import Decimal
from typing import List, Optional

from librelane.logging import info
from librelane.config import Variable
from librelane.state import DesignFormat
from librelane.steps import Step
from librelane.steps.klayout import LVS as KLayoutLVS
from librelane.common.drc import DRC as DRCObject
from librelane.steps.magic import DRC as MagicDRC
from librelane.steps.magic import MagicStep, SpiceExtraction
from librelane.steps.openroad import FillInsertion, OpenROADStep, TapEndcapInsertion


@Step.factory.register()
class ICS55KLayoutLVS(KLayoutLVS):
    """
    Layout vs. schematic with KLayout and the ICS55 LVS runset.
    """

    id = "ICS55.KLayoutLVS"
    name = "Layout Versus Schematic (KLayout, ICS55)"

    def run(self, state_in, **kwargs):
        views, metrics = self.run_ihp_sg13g2(state_in, **kwargs)
        own = metrics.get("design__lvs_error__count", 0)
        before = state_in.metrics.get("design__lvs_error__count")
        metrics["design__lvs_error__count__klayout"] = own
        if before is not None:
            metrics["design__lvs_error__count"] = int(before) + int(own)
        if state_in.get(DesignFormat.SPICE) is not None:
            views.pop(DesignFormat.SPICE, None)
        return views, metrics


@Step.factory.register()
class ICS55TapEndcapInsertion(TapEndcapInsertion):
    """
    Places endcap cells at both ends of every row, fills the top and bottom row
    of every row block with boundary cells, then places the welltap cells.
    """

    id = "ICS55.TapEndcapInsertion"
    name = "Tap / Endcap / Boundary Row Insertion (ICS55)"

    config_vars = TapEndcapInsertion.config_vars + [
        Variable(
            "ENDCAP_HORIZONTAL_CELLS",
            Optional[List[str]],
            "Cells that fill the top and bottom row of every row block (OpenROAD "
            "place_endcaps -endcap_horizontal), widest first. If unset, the step is "
            "OpenROAD.TapEndcapInsertion.",
            pdk=True,
        ),
    ]

    def get_script_path(self):
        if self.config["ENDCAP_HORIZONTAL_CELLS"]:
            return os.path.join(os.path.dirname(__file__), "scripts", "tapcell_boundary.tcl")
        return super().get_script_path()


@Step.factory.register()
class ICS55FillInsertion(FillInsertion):
    """
    Routing aware decap insertion, then the filler cells.

    The decaps (ICS55_DECAP_CELLS, plus DECAP_CELLS if set) go into the free
    row sites widest first, skipping positions where the decap's MET1 would come
    within ICS55_DECAP_MET1_MARGIN of routed MET1, where an edge keep-out is not
    free or where a density window would drop below its minimum; the detailed
    router's DRC engine (drt::check_drc) then checks the routed design, every
    decap touching a new marker is removed and its position offered to the
    narrower decaps in the next round, until a round adds nothing. FILL_CELLS
    fill the rest (as OpenROAD.FillInsertion).
    """

    id = "ICS55.FillInsertion"
    name = "Routing Aware Decap + Fill Insertion (ICS55)"

    config_vars = FillInsertion.config_vars + [
        Variable(
            "ICS55_DECAP_CELLS",
            Optional[List[str]],
            "Decap cells (wildcards allowed) placed by the routing aware decap "
            "insertion of ICS55.FillInsertion. Kept apart from DECAP_CELLS, which "
            "OpenROAD.FillInsertion places without looking at the routing.",
            pdk=True,
        ),
        Variable(
            "ICS55_DECAP_MET1_MARGIN",
            Decimal,
            "Minimum distance between a decap's MET1 (obstruction and supply pin "
            "shapes apart from the rail) and routed MET1 of another net, checked "
            "before the router's DRC engine. 0.15 um is the largest MET1 spacing "
            "of the Calibre deck below 1.5 um wide metal (MET1_S_2), which the "
            "tech LEF does not carry.",
            default=Decimal("0.15"),
            units="µm",
        ),
        Variable(
            "ICS55_DECAP_EDGE_KEEPOUT",
            Optional[List[str]],
            "Row-to-row keep-outs of decaps whose layout reaches too close to the "
            "top / bottom cell edge for an arbitrary neighbour: entries 'MASTER:"
            "top|bottom:X1:X2' (um, unmirrored master coordinates). Across that "
            "edge the x range X1..X2 of the neighbouring row must hold no cell "
            "other than fillers (cells with only rail shapes); it is then reserved "
            "for the fillers. 'MASTER:left|right:D': within D of that side the "
            "same row may only hold fillers or decaps.",
            pdk=True,
        ),
        Variable(
            "ICS55_DECAP_DENSITY_LAYERS",
            Optional[List[str]],
            "Density aware decap insertion: entries 'LAYER/DATATYPE:MIN' (GDS layer, "
            "minimum density of the row area per window). A decap is refused where it "
            "would bring a window below MIN + ICS55_DECAP_DENSITY_MARGIN, counting the "
            "free sites as filled with the densest FILL_CELLS cell that fits (for "
            "libraries whose fillers carry AA / PO, the 7-track FILLDENS). The layer "
            "areas per cell come from CELL_GDS (KLayout). Unset: no density check.",
            pdk=True,
        ),
        Variable(
            "ICS55_DECAP_DENSITY_WINDOW",
            Decimal,
            "Window size of the density aware decap insertion.",
            default=Decimal("100"),
            units="µm",
        ),
        Variable(
            "ICS55_DECAP_DENSITY_STEP",
            Decimal,
            "Window step of the density aware decap insertion (finer than the DRC "
            "rule's 50 um, so that other window alignments are covered as well).",
            default=Decimal("25"),
            units="µm",
        ),
        Variable(
            "ICS55_DECAP_DENSITY_MARGIN",
            Decimal,
            "Density margin kept above the minimum of ICS55_DECAP_DENSITY_LAYERS.",
            default=Decimal("0.01"),
        ),
        Variable(
            "ICS55_DECAP_BOUNDARY_LAYER",
            str,
            "GDS layer of the cell placement boundary, to which the layer areas of "
            "ICS55_DECAP_DENSITY_LAYERS are clipped.",
            default="351/12",
            pdk=True,
        ),
    ]

    def get_script_path(self):
        return os.path.join(os.path.dirname(__file__), "scripts", "decap_fill.tcl")

    def _areas_path(self):
        return os.path.join(self.step_dir, "cell_layer_areas.txt")

    def prepare_env(self, env, state):
        env = super().prepare_env(env, state)
        if self.config["ICS55_DECAP_DENSITY_LAYERS"]:
            env["_ICS55_CELL_LAYER_AREAS"] = self._areas_path()
        return env

    def run(self, state_in, **kwargs):
        rules = self.config["ICS55_DECAP_DENSITY_LAYERS"]
        if rules:
            gds = [str(g) for g in self.config["CELL_GDS"]]
            self.run_subprocess(
                [
                    "klayout",
                    "-b",
                    "-r",
                    os.path.join(os.path.dirname(__file__), "scripts", "cell_layer_area.py"),
                    "-rd",
                    "gds=" + " ".join(gds),
                    "-rd",
                    "layers=" + " ".join(r.split(":")[0] for r in rules),
                    "-rd",
                    "boundary=" + self.config["ICS55_DECAP_BOUNDARY_LAYER"],
                    "-rd",
                    "output=" + self._areas_path(),
                ],
                log_to=os.path.join(self.step_dir, "cell_layer_area.log"),
            )
        return super().run(state_in, **kwargs)


@Step.factory.register()
class ICS55ScanInsertion(OpenROADStep):
    """
    Replaces every flip-flop with the scan version of the same cell and stitches
    the scan chains (OpenROAD DFT).
    """

    id = "ICS55.ScanInsertion"
    name = "Scan Chain Insertion (ICS55)"

    config_vars = OpenROADStep.config_vars + [
        Variable(
            "ICS55_SCAN_CHAINS",
            Optional[int],
            "Maximum number of scan chains (set_dft_config -max_chains). Unset: OpenROAD's "
            "default, one chain per clock domain and edge.",
        ),
        Variable("ICS55_SCAN_ENABLE_PATTERN", str, "Name of the scan enable port.", default="scan_en"),
        Variable("ICS55_SCAN_IN_PATTERN", str, "Names of the scan input ports, {} is the chain number.", default="scan_in_{}"),
        Variable("ICS55_SCAN_OUT_PATTERN", str, "Names of the scan output ports, {} is the chain number.", default="scan_out_{}"),
    ]

    def get_script_path(self):
        return os.path.join(os.path.dirname(__file__), "scripts", "scan_insertion.tcl")


@Step.factory.register()
class ICS55SpiceExtraction(SpiceExtraction):
    """
    Magic SPICE extraction; for transistor level LVS (MAGIC_EXT_USE_GDS) with the
    GDS layer renumbering, subcell flattening, split gate reduction and well pin
    ties the ICS55 views need.
    """

    id = "ICS55.SpiceExtraction"
    name = "SPICE Extraction (ICS55)"

    config_vars = SpiceExtraction.config_vars + [
        Variable(
            "ICS55_EXT_TIE_PINS",
            Optional[List[str]],
            "Cell pins tied to a rail in the extracted netlist when MAGIC_EXT_USE_GDS "
            "is set ('PIN=RAIL', e.g. VNW=VDD): the netgen reference views are made "
            "with the same ties (lvs_netlist.py --tie-pins).",
            pdk=True,
        ),
        Variable(
            "ICS55_MAGIC_FLATGLOB",
            Optional[List[str]],
            "Cell name patterns flattened by Magic while reading the GDS (gds "
            "flatglob) when MAGIC_EXT_USE_GDS is set: cells whose devices are only "
            "complete with layers of the parent cell.",
            pdk=True,
        ),
    ]

    def get_script_path(self):
        return os.path.join(os.path.dirname(__file__), "scripts", "extract_spice.tcl")

    def prepare_env(self, env, state):
        env = super().prepare_env(env, state)
        if self.config["MAGIC_EXT_USE_GDS"] and env.get("CURRENT_GDS"):
            from .magic_gds import convert

            dst = os.path.join(self.step_dir, "magic_layers.gds")
            moved = convert(env["CURRENT_GDS"], dst)
            info(f"GDS in the layer numbering of ics55.tech ({moved} layers renumbered): {dst}")
            env["CURRENT_GDS"] = dst
        return env

    def run(self, state_in, **kwargs):
        views, metrics = super().run(state_in, **kwargs)
        spice = views.get(DesignFormat.SPICE)
        if self.config["MAGIC_EXT_USE_GDS"] and spice is not None:
            from .ext_netlist import parse_ties, process

            ties = parse_ties(",".join(self.config["ICS55_EXT_TIE_PINS"] or []))
            raw = str(spice) + ".magic"
            os.replace(str(spice), raw)
            ntie, nred = process(raw, str(spice), ties, True)
            info(
                f"Extracted netlist: well pins tied in {ntie} subcircuits, {nred} split stacks merged"
            )
        return views, metrics


@Step.factory.register()
class ICS55MagicDRC(MagicDRC):
    """
    Magic DRC with every DRC style of ics55.tech. The translated Calibre rules need
    more derived layers than one Magic CIF style holds, so they are split over the
    DRC variants drc(full), drc(full2), ... (libs.tech/magic/ics55_drc_waivers.json,
    "styles"); LibreLane's Magic.DRC only runs drc(full). The markers of all styles
    are merged, the Calibre rule exemptions (NODRC, SRAMALL, ... regions, which Magic
    cannot apply per rule) are applied from the GDS, and the report has the format of
    Magic.DRC (drc.magic.rpt / .lyrdb, magic__drc_error__count).
    With MAGIC_DRC_USE_GDS false (DEF / LEF abstracts) the design is flattened and the
    metal DRC copies (drcm1 ..) are painted from the routing, vias and pins
    (ics55_abstract_paint): only metal / via rules apply, no exemptions.

    meta:
      substituting_steps:
        Magic.DRC: ICS55.MagicDRC
    """

    id = "ICS55.MagicDRC"
    name = "DRC (ICS55, all Magic DRC styles)"

    config_vars = MagicDRC.config_vars + [
        Variable(
            "ICS55_MAGIC_DRC_STYLES",
            Optional[List[str]],
            "Magic DRC styles to run; default: the 'styles' list of "
            "libs.tech/magic/ics55_drc_waivers.json.",
        ),
    ]

    def _waivers_json(self):
        return os.path.join(
            self.config["PDK_ROOT"], self.config["PDK"], "libs.tech", "magic", "ics55_drc_waivers.json"
        )

    def get_script_path(self):
        return os.path.join(os.path.dirname(__file__), "scripts", "magic_drc.tcl")

    def prepare_env(self, env, state):
        env = super().prepare_env(env, state)
        styles = self.config["ICS55_MAGIC_DRC_STYLES"]
        if not styles:
            with open(self._waivers_json()) as f:
                styles = json.load(f)["styles"]
        env["ICS55_MAGIC_DRC_STYLES"] = " ".join("{%s}" % s for s in styles)
        if self.config["MAGIC_DRC_USE_GDS"] and env.get("CURRENT_GDS"):
            # marker layers above 255 (NODRC, PSUB, HRPBLK, SUBCKTLVS ...) for Magic
            from .magic_gds import convert

            dst = os.path.join(self.step_dir, "magic_layers.gds")
            convert(env["CURRENT_GDS"], dst)
            env["CURRENT_GDS"] = dst
        return env

    def run(self, state_in, **kwargs):
        from .magic_drc import apply_waivers, read_raw, write_librelane_report

        views, metrics = MagicStep.run(self, state_in, **kwargs)
        reports = os.path.join(self.step_dir, "reports")
        markers = read_raw(os.path.join(reports, "drc.magic.raw"))
        gds = str(state_in[DesignFormat.GDS]) if self.config["MAGIC_DRC_USE_GDS"] else None
        kept, dropped = apply_waivers(markers, self._waivers_json(), gds, self.config["DESIGN_NAME"])
        info(f"Magic DRC: {len(markers)} markers, {dropped} in rule exemption regions")
        rpt = os.path.join(reports, "drc.magic.rpt")
        write_librelane_report(kept, self.config["DESIGN_NAME"], rpt)
        with open(rpt, encoding="utf8") as f:
            drc, count = DRCObject.from_magic(f)
        with open(os.path.join(reports, "drc.magic.lyrdb"), "wb") as f:
            drc.to_klayout_xml(f)
        metrics["magic__drc_error__count"] = count
        return views, metrics

