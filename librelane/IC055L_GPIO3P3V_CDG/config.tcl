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

# The pins that become the chip's terminals
set ::env(PAD_PLACE_IO_TERMINALS) [list \
    "PDBSDU/PAD" \
    "PDISDU/PAD" \
    "PVDD1/VDD" \
    "PVSS1/VSS" \
    "PVSS3/VSS" \
    "PVDD2/VDDD" \
    "PVDDPOC/VDDD" \
    "PVSS2/VSSD" \
]
