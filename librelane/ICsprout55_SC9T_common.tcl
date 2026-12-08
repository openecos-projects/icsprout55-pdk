# Shared configuration of the vendor 9-track standard cell libraries
# (ICsprout55_9T{S,H,L}VT_basic, ICS55 v2, the default).
#
# The three Vt flavours have exactly the same 719 cells and differ only in the
# cell name suffix (_9TSVT / _9THVT / _9TLVT), so each library's config.tcl
# only sources this file and everything below is derived from
# STD_CELL_LIBRARY. The view selection (cell LEF / GDS / liberty) is in the PDK
# config.tcl; the technology LEF is the same N551P6M_ecos.lef as for the 7-track
# libraries.

if { ![regexp {^ICsprout55(_9T[A-Z]+)_basic$} $::env(STD_CELL_LIBRARY) -> sfx] } {
    error "ICsprout55_SC9T_common.tcl sourced for '$::env(STD_CELL_LIBRARY)', which is not an ICsprout55 SC9T library"
}

set scl_tech_dir "$::env(PDK_ROOT)/$::env(PDK)/libs.tech/librelane/$::env(STD_CELL_LIBRARY)"

# Synthesis mapping
 # Latch mapping
set ::env(SYNTH_LATCH_MAP) "$scl_tech_dir/latch_map.v"

 # MUX4 mapping
set ::env(SYNTH_MUX4_MAP) "$scl_tech_dir/mux4_map.v"

 # MUX2 mapping
set ::env(SYNTH_MUX_MAP) "$scl_tech_dir/mux2_map.v"

# Tri-state buffer mapping
set ::env(SYNTH_TRISTATE_MAP) "$scl_tech_dir/tribuff_map.v"

# --- Power / ground pins ----------------------------------------------------
# Every cell of these libraries also has the well bias pins VNW (nwell, on PP)
# and VPW (pwell, on NP) besides the MET1 VDD / VSS rails. They are tied to the
# rails by the well taps in the layout, so they have to join the same global
# nets or the extracted netlist (OpenROAD write_cdl -> KLayout LVS) would show
# them floating. They are not on a routing layer, so PDN never straps them.
set ::env(SCL_POWER_PINS) [list "VDD" "VNW"]
set ::env(SCL_GROUND_PINS) [list "VSS" "VPW"]

# --- Placement site --------------------------------------------------------------
# Declared by the cell LEF itself (0.2 x 1.8 um, the same geometry as the
# technology LEF's "core9").
set ::env(PLACE_SITE) "SC9T_site"

# Welltap insertion. TAPX1 ties nwell to VDD and pwell to VSS through its own
# contacts under the rails (TAPVNPWX1 is the variant with VNW / VPW brought out
# on MET1 for separate biasing and is not used here).
set ::env(WELLTAP_CELL) "TAPX1${sfx}"
set ::env(FP_TAPCELL_DIST) 15
# As in the 7-track libraries there are no endcap cells; ENDCAP_CELL is
# intentionally unset.
# see: https://github.com/openecos-projects/ecos-studio/issues/47

# --- Excluded cells ----------------------------------------------------------------
# Logic synthesis only (delay, clock and scan cells). The liberty itself marks the gate
# array (G*), filler, tie, tap and bus holder cells dont_use.
set ::env(SYNTH_EXCLUDED_CELL_FILE) "$scl_tech_dir/synth_exclude.cells"
# Place and route: only the cells the detailed router cannot reach (XNOR4X2, DRT-0073)
set ::env(PNR_EXCLUDED_CELL_FILE) "$scl_tech_dir/pnr_exclude.cells"

# --- Synthesis cells -------------------------------------------------------------
set ::env(SYNTH_DRIVING_CELL) "INVX8${sfx}/Y"
set ::env(OUTPUT_CAP_LOAD) 33.5
set ::env(SYNTH_BUFFER_CELL) "BUFX4${sfx}/A/Y"
set ::env(SYNTH_TIEHI_CELL) "TIEHIX1${sfx}/Y"
set ::env(SYNTH_TIELO_CELL) "TIELOX1${sfx}/Y"

# --- Fill / decap / tap cells ----------------------------------------------------
# Decaps only through the routing aware step ICS55.FillInsertion (librelane_plugin_ics55,
# substitute OpenROAD.FillInsertion). OpenROAD fill insertion runs after detailed
# routing and is not routing aware, and the FILLCAP* / GFILL* cells of these libraries
# have their internal nodes on MET1 (see the MET1 OBS of the FILLCAP32 cells). Inserting
# them with DECAP_CELLS shorts those nodes to whatever MET1 the router already put in
# the gap -- found with the demo_counter LVS, where three FILLCAP32 decaps landed on the
# MET1 jogs to the output buffers -- so DECAP_CELLS stays empty. The plain FILL* cells
# have no devices and no MET1 outside the rails, so they are safe.
set ::env(DECAP_CELLS) [list]
set ::env(ICS55_DECAP_CELLS) [list \
    "FILLCAP32${sfx}" \
    "FILLCAP16${sfx}" \
    "FILLCAP8${sfx}" \
    "FILLCAP4${sfx}" \
]
# The decaps have 9 - 22 % PO (FILLCAP4 8.9 %, FILLCAP32 21.8 %): they are only placed while every
# 100 um window of the row area keeps AA >= 20 % (ACT_D_1) and PO >= 25 % (+ ICS55_DECAP_DENSITY_MARGIN),
# with the free sites counted as FILLDENS. PO 25 % instead of the rule's 20 %: a chip window also
# covers areas below 20 % PO (core margin, macro halos, the IO ring); with 20 % here the decaps took
# the rows down to 21 % PO (demo_counter, 2026-12-08: 842 decaps, 91 % of the filled area).
set ::env(ICS55_DECAP_DENSITY_LAYERS) [list "2/1:0.20" "41/1:0.25"]
# The density filler cells FILLDENS{4..64} (field poly + floating well-type AA, PO 33.8 % / AA 21.4 %;
# own GDS / LEF / CDL from stdcell_fixed/<lib>/filldens, hacking/stdcell_fix/density_fill9.py)
# carry the PO density of the rows (PO_D_2 >= 20 % per 100 um window; dummy fill cannot enter the
# rows, and the vendor FILL4 .. FILL32 have only 11 - 14 % PO). FILL1 / FILL2 close the gaps below 4 sites;
# the larger plain fillers are left out: OpenROAD fills largest first and would take them instead.
# Explicit names, not "FILL*": that would also match the FILLCAP decaps and the GFILL* variants,
# which carry a well tie on MET1.
set ::env(FILL_CELLS) [list "FILLDENS*${sfx}" "FILL2${sfx}" "FILL1${sfx}"]

# Antenna diode. Unlike the 7-track libraries these do have one.
set ::env(DIODE_CELL) "ANTENNAX1${sfx}/A"

# Placement cell padding in sites, as for the 7-track libraries.
set ::env(GPL_CELL_PADDING) 0
set ::env(DPL_CELL_PADDING) 0

set ::env(CELL_PAD_EXCLUDE) [list \
    "FILL*${sfx}" \
    "GFILL*${sfx}" \
    "TAP*${sfx}" \
    "TIEHIX1${sfx}" \
    "TIELOX1${sfx}" \
    "GTIEHIX1${sfx}" \
    "GTIELOX1${sfx}" \
]

# --- PDN -------------------------------------------------------------------------
# The VDD / VSS MET1 pins are 0.3 um tall, centred on the row boundary.
set ::env(PDN_RAIL_WIDTH) 0.3

# Transistor level Magic extraction (ICS55.SpiceExtraction with MAGIC_EXT_USE_GDS): the cells'
# well bias pins are tied to the rails, as in the netgen reference views (install.sh,
# lvs_netlist.py --tie-pins); netgen does not check the wells, KLayout LVS does
set ::env(ICS55_EXT_TIE_PINS) [list VNW=VDD VPW=VSS]

# --- Clock tree synthesis --------------------------------------------------------
# These libraries have dedicated balanced clock buffers (CLKBUF*).
set ::env(CTS_ROOT_BUFFER) "CLKBUFX16${sfx}"
set ::env(CTS_CLK_BUFFERS) [list "CLKBUFX4${sfx}" "CLKBUFX8${sfx}" "CLKBUFX16${sfx}"]

# --- Constraints -----------------------------------------------------------------
# Same values as the 7-track libraries.
set ::env(MAX_FANOUT_CONSTRAINT) 10
set ::env(CLOCK_UNCERTAINTY_CONSTRAINT) 0.25
set ::env(CLOCK_TRANSITION_CONSTRAINT) 0.15
set ::env(TIME_DERATING_CONSTRAINT) 5
set ::env(IO_DELAY_CONSTRAINT) 20

set ::env(TRISTATE_CELLS) [list "TBUF*${sfx}"]
