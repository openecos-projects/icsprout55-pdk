# IO library ics55io: IO cells generated with c4m-flexio (hacking/io_gen, iocell_gen/ics55io).
# EXPERIMENTAL: not silicon proven, not ESD / latch-up qualified (clamps and drivers are ESD
# devices of the DRC deck and pass ESDN_* / ESDP_* / ESD_*; robustness only estimated,
# hacking/io_gen/ESD_ESTIMATES.md), no power-on control: VDD must be up before IOVDD
# and IOVDD down before VDD (power-on control: SYMBI-91).
# The only IO library of this PDK and the default (`--pad ics55io`); the views and the liberty
# files are picked in the PDK config.tcl. The vendor IC055L_GPIO3P3V_CDG is excluded (its GDS has
# no active / gate poly layers, SYMBI-94).

# Sites of the LEF: ics55io_site 1 x 180 um (the narrowest filler, IO cells are 80 um wide) and
# ics55io_corner_site 180 x 180 um. The cells have their pad side at y = 0 and the core side at
# y = 180 like the vendor cells, so the default rotations apply.
set ::env(PAD_SITE_NAME) "ics55io_site"
set ::env(PAD_CORNER_SITE_NAME) "ics55io_corner_site"
set ::env(PAD_CORNER) "C4MIO_Corner"
set ::env(PAD_FILLERS) "\
    C4MIO_Filler10000 \
    C4MIO_Filler4000 \
    C4MIO_Filler2000 \
    C4MIO_Filler1000 \
    C4MIO_Filler400 \
    C4MIO_Filler200 \
"

# Bond pads are separate cells (C4MIO_Bondpad: 60 x 60 um CB opening on T4M2, ALPAD, 63 x 63 um
# outline), outside the IO cell: their T4M2 overlaps the 3 um pad pin at the pad edge of the cell
# (offset from the cell origin: x 8.5, y 1.5 - 63). The pad ring therefore starts 61.5 um plus the
# seal ring (10 um ring + 10 um isolation, PDK config) further in: PAD_EDGE_SPACING 85.
set ::env(PAD_BONDPAD_NAME) "C4MIO_Bondpad"
set ::env(PAD_BONDPAD_WIDTH) "63"
set ::env(PAD_BONDPAD_HEIGHT) "63"
set ::env(PAD_BONDPAD_OFFSETS) [dict create]
dict set ::env(PAD_BONDPAD_OFFSETS) "^C4MIO_IOPad" "8.5, -61.5"
set ::env(PAD_EDGE_SPACING) 85

# Chip terminals: place_bondpad connects the pad pin of every bond pad to the net of the IO
# cell's pad (or supply) pin under it and makes a T4M2 terminal on it, for the supply pads too.
# PAD_PLACE_IO_TERMINALS is therefore not set (it looks for pin shapes on the top routing layer,
# RDL, which these cells do not use).

# The deck switches of the ics55io IO devices (IO=1825 / TGOX_25) are set in the PDK config.tcl
# (the define dicts are made there; "dict set" on them here fails in LibreLane's Tcl bridge).

# Magic transistor level extraction (ICS55.SpiceExtraction with MAGIC_EXT_USE_GDS): the
# implants of the subcells (guard rings, clamps, level shifters, the small logic cells) are
# drawn in the IO cells, and Magic derives the device types per cell, so these subcells are
# flattened while the GDS is read (hacking/magic/testing/lvs_lib.py does the same).
set ::env(ICS55_MAGIC_FLATGLOB) [list C4MIO_GuardRing_* C4MIO_Level* C4MIO_sc_* \
    C4MIO_SecondaryProtection C4MIO_Gate* C4MIO_Clamp_* C4MIO_RCClamp* C4MIO_DC* \
    C4MIO_PowerOnDetect]
