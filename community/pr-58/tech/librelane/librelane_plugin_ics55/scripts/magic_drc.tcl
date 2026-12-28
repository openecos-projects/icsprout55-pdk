# ICS55.MagicDRC: LibreLane's magic/drc.tcl, with every DRC style of ics55.tech
# (ICS55_MAGIC_DRC_STYLES) instead of drc(full) only. Writes the raw markers to
# reports/drc.magic.raw; the step applies the rule exemptions and writes drc.magic.rpt.

crashbackups disable
locking disable
units internal

if { [info exists ::env(MAGIC_DRC_MAGLEFS)] } {
    foreach {maglef} $::env(MAGIC_DRC_MAGLEFS) {
        puts "Loading maglef view: $maglef"
        load $maglef
    }
}
gds noduplicates true
gds readonly true
gds maskhints true
if { [info exists ::env(MAGIC_GDS_FLATGLOB)] } {
    foreach {gds_flatglob} $::env(MAGIC_GDS_FLATGLOB) {
        gds flatglob $gds_flatglob
    }
}
source [file join [file dirname [info script]] ics55_drc_all.tcl]
set drc_cell $::env(DESIGN_NAME)
if { $::env(MAGIC_DRC_USE_GDS) } {
    gds read $::env(CURRENT_GDS)
} else {
    source $::env(SCRIPTS_DIR)/magic/common/read.tcl
    read_tech_lef
    read_pdk_lef
    read_macro_lef
    read_extra_lef
    read_pad_lef
    read_def
    # the translated rules need the drawn-layer copies (drcm1 ..) that only the GDS reader
    # fills: flatten and paint them from the metal (ics55_drc_all.tcl)
    set drc_cell [ics55_abstract_paint $::env(DESIGN_NAME)]
    puts stdout "\[INFO\] Abstract views: metal DRC copies painted in $drc_cell"
}

set report_dir $::env(STEP_DIR)/reports
file mkdir $report_dir
magic::suspendall
puts stdout "\[INFO\] DRC styles: $::env(ICS55_MAGIC_DRC_STYLES)"
ics55_drc_all $drc_cell $::env(ICS55_MAGIC_DRC_STYLES) $report_dir/drc.magic.raw
puts stdout "\[INFO\] DRC Checking DONE ($report_dir/drc.magic.raw)"

set views_dir $::env(STEP_DIR)/views
file mkdir $views_dir
save $views_dir/$::env(DESIGN_NAME).drc.mag
