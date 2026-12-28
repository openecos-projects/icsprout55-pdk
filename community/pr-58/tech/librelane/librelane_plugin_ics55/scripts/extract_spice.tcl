# ICS55.SpiceExtraction: LibreLane's Magic extraction script, with the cells of
# ICS55_MAGIC_FLATGLOB flattened while the GDS is read (MAGIC_EXT_USE_GDS).
if { $::env(MAGIC_EXT_USE_GDS) && [info exists ::env(ICS55_MAGIC_FLATGLOB)] } {
    foreach pattern $::env(ICS55_MAGIC_FLATGLOB) {
        puts "> gds flatglob $pattern"
        gds flatglob $pattern
    }
}
source $::env(SCRIPTS_DIR)/magic/extract_spice.tcl
