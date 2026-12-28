# IO library IC055L_GPIO3P3V_CDG (ICS55 v2): the pad ring settings of the LibreLane Chip flow.
# The views are selected in the PDK config.tcl.

# Sites of the IO LEF: IOSite (0.001 x 119.5, IO cells are 30 um wide) and CornerSite
set ::env(PAD_SITE_NAME) "IOSite"
set ::env(PAD_CORNER_SITE_NAME) "CornerSite"
set ::env(PAD_CORNER) "PCORNER"
set ::env(PAD_FILLERS) "\
    PFILL10 \
    PFILL5 \
    PFILL2 \
    PFILL1 \
    PFILL01 \
    PFILL001 \
    PFILL0005 \
    PFILL0001 \
"

# Bond pads are separate cells (IC055L_PAD_1P6M_5IM_T4M2.lef). PAD_P50_DUP_LINE_B has the
# outline of an IO cell, so it sits on it with no offset: its MET4 shape covers the MET4
# pad shape of the cell (signal pads: pin PAD; supply pads: the supply pin they bring in).
set ::env(PAD_BONDPAD_NAME) "PAD_P50_DUP_LINE_B"
set ::env(PAD_BONDPAD_WIDTH) "30"
set ::env(PAD_BONDPAD_HEIGHT) "119.5"
set ::env(PAD_BONDPAD_OFFSETS) [dict create]
dict set ::env(PAD_BONDPAD_OFFSETS) "^P(DBSDU|DISDU|VDD|VSS|ANA)" "0.0, 0.0"

# Chip terminals: place_bondpad connects the pad pin of every bond pad to the net of the IO cell's pad (or supply) pin
# under it and makes a T4M2 terminal on it (the bond pad LEF has a T4M2 pin, tech/scripts/pad_lef.py), as for ics55io.
# PAD_PLACE_IO_TERMINALS is therefore not set (it looks for pin shapes on the top routing layer, RDL, which the PAD pins
# of the IO cells (MET4) are not on).
