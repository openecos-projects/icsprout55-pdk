# Magic DRC of the loaded cell with every DRC style of ics55.tech.
#
# The translated Calibre rules need more derived (CIF) layers than one Magic CIF style
# holds (255), so the generator (hacking/magic/svrf2magic_drc.py) splits them into several
# cifoutput styles, each checked by its own DRC variant: drc(full) has the native rules and
# the first part, drc(full2), drc(full3) ... the rest. The list is "styles" in
# libs.tech/magic/ics55_drc_waivers.json.
#
# The check runs flat and in one DRC tile, like KLayout's flat mode:
#   - Magic checks every cell definition on its own: a rule on connected regions (NW1_R_1
#     "NW without a tap": the tap cell is another cell) would flag every cell. The cell is
#     flattened into <cell>__drcflat.
#   - Magic builds the derived layers per DRC tile (step size, 16 x the largest rule
#     distance by default) plus a small halo: the region selections (INTERACT, ENCLOSE ...,
#     done with bloat-all) would be cut at the tile edges. DRCInteractionCheck places the
#     tiles at odd multiples of half the step size (-step/2 .. step/2, ...), so the design is
#     moved to positive coordinates (the markers are moved back) and the step size is twice
#     its size: the one tile -step/2 .. step/2 holds it all. Magic resets the step size
#     when it loads the CIF style of a DRC style (at the first check), so a dummy check
#     of a small box comes first (`drc statistics` shows the squares processed).
#   The internal grid is set to 5 nm (scalegrid 1 2) before the check.
#   Memory therefore grows with the design (every derived layer of a style over the whole
#   design at once).
#
# ics55_drc_all <cell> <styles> <outfile>
#   writes one line per error box: style <TAB> why <TAB> x1 y1 x2 y2 (um, coordinates of
#   <cell>). The LEF width / spacing rules of "variants *" are in every style: identical
#   lines of different styles are written once.

# ics55_abstract_paint <cell>
#   For a design read from DEF / LEF (abstract views, MAGIC_DRC_USE_GDS false). The translated
#   rules are built on the drawn-layer copies drcm1 .. drcm7 (and drcact, drcpoly, ...; see
#   hacking/magic/README.md), which only the GDS reader (cifinput "layer drcm1 MET1 and-not
#   M1slot", ...) fills. Read from DEF / LEF, routing, vias and pins are painted as m1 / via1 ...
#   only and the copies stay empty: every rule of the form "Vn NOT METn" then fires on every via
#   cut (V1_EN_* .. V4_EN_* in drc(full2), 1.4 M markers on demo_chip) and the other metal rules
#   see nothing. So the design is flattened and every metal copy is painted from the CIF output
#   layer of the gdsii style (`cif paint MET1 drcm1` ...), i.e. from exactly the MET1 .. RDL a
#   GDS written by Magic would hold (no LEF OBS: those are obsm* types, not written). This is
#   what the GDS reader would make of that stream-out (abstracts have no slots and no front-end
#   layers, so drcact, drcpoly, drcct, drcctbar, drcnwres stay empty either way). The list
#   follows the DRC copies of hacking/magic/gen_magic_tech.py (drcmN <- METn / T4M2 / RDL).
#   A real GDS write + read of the flat cell does the same but is slower (demo_chip: whole step
#   5.5 min instead of 4.5 min) and needs scratch space. Checked: demo_counter read from DEF
#   8596 V*_EN markers before, 0 after; with a drcm2 patch erased over a V1 cut the V1 / V2
#   enclosure rules fire again. demo_chip on abstracts 1404684 -> 0.
#   Returns the name of the cell to check (<cell>__abs, same coordinates as <cell>).
proc ics55_abstract_paint {cell} {
    catch {magic::crashbackups disable}
    load $cell
    set abs ${cell}__abs
    flatten -nolabels $abs
    load $abs
    select top cell
    cif ostyle gdsii
    foreach {ciflayer type} {MET1 drcm1 MET2 drcm2 MET3 drcm3 MET4 drcm4 MET5 drcm5 T4M2 drcm6 RDL drcm7} {
        cif paint $ciflayer $type
    }
    return $abs
}

proc ics55_drc_all {cell styles outfile} {
    # no periodic crash backups (every 10 min the whole database: with the flat design
    # and its error tiles that wrote tens of GB during a long check)
    catch {magic::crashbackups disable}
    load $cell
    # the 5 nm grid of the PDK (the tech grid is 10 nm; Magic rescales when the GDS needs
    # it). Always rescaled: the area limits of "close" in the DRC styles assume it
    if {[cif scale out] > 0.0075} { scalegrid 1 2 }
    set flat ${cell}__drcflat
    flatten -nolabels $flat
    load $flat
    select top cell
    units internal
    drc euclidean on
    set bb [box values]
    set dx [expr {[lindex $bb 0] < 0 ? -[lindex $bb 0] : 0}]
    set dy [expr {[lindex $bb 1] < 0 ? -[lindex $bb 1] : 0}]
    if {$dx != 0 || $dy != 0} {
        box values {*}$bb
        select area
        if {$dx != 0} { move e $dx }
        if {$dy != 0} { move n $dy }
        select clear
        select top cell
        set bb [box values]
    }
    set step [expr {2 * max([lindex $bb 2], [lindex $bb 3]) + 200}]
    set oscale [cif scale out]
    set fo [open $outfile w]
    set seen [dict create]
    foreach st $styles {
        drc style $st
        # Magic loads the CIF style of the DRC at the first check and then resets the step
        # size to its default (16 x the halo): a first check of a small box in the design
        # loads it (an area without cells is not checked), the step size is set after that
        box values [lindex $bb 0] [lindex $bb 1] [expr {[lindex $bb 0] + 10}] [expr {[lindex $bb 1] + 10}]
        drc check
        drc catchup
        drc *stepsize $step
        select top cell
        drc check
        drc catchup
        foreach {why boxes} [drc listall why] {
            foreach b $boxes {
                set c [format "%.4f %.4f %.4f %.4f" \
                    [expr {$oscale * ([lindex $b 0] - $dx)}] [expr {$oscale * ([lindex $b 1] - $dy)}] \
                    [expr {$oscale * ([lindex $b 2] - $dx)}] [expr {$oscale * ([lindex $b 3] - $dy)}]]
                set key "$why|$c"
                if {[dict exists $seen $key]} { continue }
                dict set seen $key 1
                puts $fo "$st\t$why\t$c"
            }
        }
    }
    close $fo
}
