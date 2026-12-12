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

# ICS55.FillInsertion: routing aware decap insertion, then the fillers.
#
# OpenROAD filler_placement (OpenROAD.FillInsertion) runs after detailed routing
# and does not look at the routing: decap cells with internal MET1 short to the
# MET1 the router left in the gaps. Here the decaps (ICS55_DECAP_CELLS, plus
# DECAP_CELLS if set) are placed into the free row sites widest first, then the
# design is checked with the detailed router's own DRC engine (drt::check_drc:
# the tech LEF rules the router routed with, shorts, spacing, end of line, cut
# spacing). Every decap that touches a marker is removed and its position is not
# tried again with that cell; the sites are offered to the narrower decaps in
# the next round. Rounds repeat until no new decap is placed. Markers that were
# there before (route DRC) are kept out of the attribution. The remaining sites
# get FILL_CELLS (OpenROAD filler_placement, as in OpenROAD.FillInsertion).
source $::env(SCRIPTS_DIR)/openroad/common/io.tcl
source $::env(SCRIPTS_DIR)/openroad/common/set_power_nets.tcl
read_current_odb

set db [ord::get_db]
set block [ord::get_db_block]
set dbu [[$db getTech] getDbUnitsPerMicron]

proc masters_matching {patterns} {
    set out [list]
    foreach lib [[ord::get_db] getLibs] {
        foreach m [$lib getMasters] {
            foreach p $patterns {
                if { [string match [string map {' {}} $p] [$m getName]] } {
                    lappend out $m
                    break
                }
            }
        }
    }
    return $out
}

set decap_patterns [list]
foreach var {ICS55_DECAP_CELLS DECAP_CELLS} {
    if { [info exists ::env($var)] } {
        foreach p $::env($var) { lappend decap_patterns $p }
    }
}
set decaps [list]
foreach m [masters_matching $decap_patterns] {
    lappend decaps [list [$m getWidth] $m]
}
set decaps [lsort -integer -decreasing -index 0 $decaps]
puts "Decap cells (widest first): [join [lmap d $decaps {[lindex $d 1] getName}] { }]"

# --- DRC markers ------------------------------------------------------------
set tmp_dir $::env(STEP_DIR)
proc read_markers {path dbu} {
    # list of {type x1 y1 x2 y2 layer {inst:name ...}} in DBU
    set out [list]
    set f [open $path r]
    set type ""
    set insts [list]
    while { [gets $f line] >= 0 } {
        if { [regexp {violation type:\s*(.*)$} $line -> t] } {
            set type [string trim $t]
            set insts [list]
        } elseif { [regexp {srcs:(.*)$} $line -> srcs] } {
            set insts [regexp -all -inline {inst:\S+} $srcs]
        } elseif { [regexp {bbox = \(\s*([-0-9.]+),\s*([-0-9.]+)\s*\) - \(\s*([-0-9.]+),\s*([-0-9.]+)\s*\) on Layer (\S+)} $line -> x1 y1 x2 y2 l] } {
            lappend out [list $type [expr {round($x1 * $dbu)}] [expr {round($y1 * $dbu)}] \
                [expr {round($x2 * $dbu)}] [expr {round($y2 * $dbu)}] $l $insts]
        }
    }
    close $f
    return $out
}
set round_no 0
proc run_check {} {
    global tmp_dir round_no dbu
    set path "$tmp_dir/decap_drc_$round_no.rpt"
    incr round_no
    drt::check_drc -output_file $path
    return [read_markers $path $dbu]
}

if { [llength $decaps] == 0 } {
    puts "No decap cells (ICS55_DECAP_CELLS / DECAP_CELLS): fillers only."
    set placed [dict create]
} else {
    # --- Rows and free sites ------------------------------------------------
    # row key: index into rows; per row: x0 y0 site_w count orient site_name
    set rows [list]
    set rows_at_y [dict create]
    foreach row [$block getRows] {
        lassign [$row getOrigin] x0 y0
        set site [$row getSite]
        set i [llength $rows]
        lappend rows [list $x0 $y0 [$site getWidth] [$row getSiteCount] [$row getOrient] \
            [$site getName] [$site getHeight] [$row getSpacing]]
        dict lappend rows_at_y $y0 $i
    }
    set row_ys [lsort -integer [dict keys $rows_at_y]]

    proc rows_overlapping {ylo yhi} {
        # rows whose y span intersects [ylo, yhi) (open at the top)
        global rows rows_at_y row_ys
        set out [list]
        foreach y $row_ys {
            if { $y >= $yhi } { break }
            foreach i [dict get $rows_at_y $y] {
                set h [lindex $rows $i 6]
                if { $y + $h > $ylo } { lappend out $i }
            }
        }
        return $out
    }

    # occupied site intervals per row (occ: no decap may go there; solid: cells
    # other than the fillers / boundary fillers, for the edge keep-out check)
    set occ [dict create]
    set solid [dict create]
    set cells [dict create] ;# like solid, without the decaps placed here
    proc mark_box {var x1 y1 x2 y2} {
        global rows
        upvar #0 $var target
        foreach i [rows_overlapping $y1 $y2] {
            lassign [lindex $rows $i] x0 y0 sw n
            set step [lindex $rows $i 7]
            if { $step <= 0 } { set step $sw }
            set a [expr {int(floor(double($x1 - $x0) / $step))}]
            set b [expr {int(ceil(double($x2 - $x0) / $step))}]
            if { $b <= 0 || $a >= $n } { continue }
            if { $a < 0 } { set a 0 }
            if { $b > $n } { set b $n }
            dict lappend target $i [list $a $b]
        }
    }
    # filler-like: no signal pin, no obstruction, supply pins only as full width
    # rails on the cell edge (FILLER*, FILLDENS*, FILL*)
    set filler_cache [dict create]
    proc is_filler {m} {
        global filler_cache
        set name [$m getName]
        if { [dict exists $filler_cache $name] } { return [dict get $filler_cache $name] }
        set ok [expr {[llength [$m getObstructions]] == 0}]
        set w [$m getWidth]
        set h [$m getHeight]
        foreach mt [$m getMTerms] {
            if { !$ok } { break }
            set st [$mt getSigType]
            if { $st ne "POWER" && $st ne "GROUND" } { set ok 0; break }
            foreach mp [$mt getMPins] {
                foreach b [$mp getGeometry] {
                    if { [$b xMin] > 0 || [$b xMax] < $w || ([$b yMin] > 0 && [$b yMax] < $h) } {
                        set ok 0
                    }
                }
            }
        }
        dict set filler_cache $name $ok
        return $ok
    }
    foreach inst [$block getInsts] {
        set st [$inst getPlacementStatus]
        if { $st eq "NONE" || $st eq "UNPLACED" } { continue }
        set bb [$inst getBBox]
        mark_box occ [$bb xMin] [$bb yMin] [$bb xMax] [$bb yMax]
        if { ![is_filler [$inst getMaster]] } {
            mark_box solid [$bb xMin] [$bb yMin] [$bb xMax] [$bb yMax]
            mark_box cells [$bb xMin] [$bb yMin] [$bb xMax] [$bb yMax]
        }
    }
    foreach blk [$block getBlockages] {
        set bb [$blk getBBox]
        mark_box occ [$bb xMin] [$bb yMin] [$bb xMax] [$bb yMax]
        mark_box solid [$bb xMin] [$bb yMin] [$bb xMax] [$bb yMax]
    }

    # --- Edge keep-out (row above / below) ------------------------------------
    # ICS55_DECAP_EDGE_KEEPOUT: "MASTER:top|bottom:X1:X2" (um, master coordinates,
    # unmirrored). Across that edge, the x range X1..X2 of the neighbouring row must
    # hold no cell other than fillers (checked against the placed cells, reserved
    # for fillers once the decap is placed). "MASTER:left|right:D": within D of that
    # side the same row may only hold fillers or decaps. For decaps whose layout reaches too
    # close to the top / bottom cell edge for an arbitrary neighbour (7-track
    # FILLCAP4: wide poly 0.06 from the edge, PO_S_2; a wide VSS stub on the rail,
    # MET1_S_2).
    set keepout [dict create]
    if { [info exists ::env(ICS55_DECAP_EDGE_KEEPOUT)] } {
        foreach k $::env(ICS55_DECAP_EDGE_KEEPOUT) {
            lassign [split $k ":"] km ke kx1 kx2
            if { $ke ni {top bottom left right} } {
                error "ICS55_DECAP_EDGE_KEEPOUT: edge must be top, bottom, left or right in '$k'"
            }
            if { $kx2 eq "" } { set kx2 0 }
            dict lappend keepout $km [list $ke [expr {round($kx1 * $dbu)}] [expr {round($kx2 * $dbu)}]]
        }
    }
    proc intervals_overlap {ivs a b} {
        foreach iv $ivs {
            lassign $iv c d
            if { $c < $b && $a < $d } { return 1 }
        }
        return 0
    }
    # adjacent row sites {row a b} for keep-out k of master m placed at x in row i
    proc keepout_sites {i x m orient k} {
        global rows
        lassign [lindex $rows $i] x0 y0 sw n o sname sh
        lassign $k edge kx1 kx2
        set w [$m getWidth]
        if { $orient eq "MY" || $orient eq "R180" } {
            set ax1 [expr {$x + $w - $kx2}]
            set ax2 [expr {$x + $w - $kx1}]
        } else {
            set ax1 [expr {$x + $kx1}]
            set ax2 [expr {$x + $kx2}]
        }
        set up [expr {($edge eq "top") == ($orient eq "R0" || $orient eq "MY")}]
        if { $up } {
            set rr [rows_overlapping [expr {$y0 + $sh}] [expr {$y0 + $sh + 1}]]
        } else {
            set rr [rows_overlapping [expr {$y0 - 1}] $y0]
        }
        set out [list]
        foreach j $rr {
            lassign [lindex $rows $j] jx0 jy0 jsw jn
            set step [lindex $rows $j 7]
            if { $step <= 0 } { set step $jsw }
            set a [expr {int(floor(double($ax1 - $jx0) / $step))}]
            set b [expr {int(ceil(double($ax2 - $jx0) / $step))}]
            if { $b <= 0 || $a >= $jn } { continue }
            if { $a < 0 } { set a 0 }
            if { $b > $jn } { set b $jn }
            lappend out [list $j $a $b]
        }
        return $out
    }

    proc free_intervals {i} {
        global rows occ
        set n [lindex $rows $i 3]
        set ivs [list]
        if { [dict exists $occ $i] } {
            set ivs [lsort -integer -index 0 [dict get $occ $i]]
        }
        set out [list]
        set p 0
        foreach iv $ivs {
            lassign $iv a b
            if { $a > $p } { lappend out [list $p $a] }
            if { $b > $p } { set p $b }
        }
        if { $p < $n } { lappend out [list $p $n] }
        return $out
    }

    # usable decaps per row site: {width_in_sites master}
    proc decaps_for_row {i} {
        global rows decaps
        lassign [lindex $rows $i] x0 y0 sw n orient sname sh
        set out [list]
        foreach d $decaps {
            set m [lindex $d 1]
            if { [[$m getSite] getName] ne $sname } { continue }
            if { [$m getHeight] != $sh } { continue }
            set w [lindex $d 0]
            if { $w % $sw != 0 } { continue }
            lappend out [list [expr {$w / $sw}] $m]
        }
        return $out
    }

    # baseline markers (route DRC) are not attributed to decaps
    set_global_connections
    set base_markers [run_check]
    set base_set [dict create]
    foreach mk $base_markers { dict set base_set $mk 1 }
    puts "Detailed router DRC before decap insertion: [llength $base_markers] marker(s)"

    set failed [dict create]   ;# "row site master" -> 1

    # --- Geometric prefilter ----------------------------------------------
    # The router's rule set (tech LEF) lacks some Calibre MET1 rules (MET1_S_2:
    # 0.15 next to MET1 >= 0.42 wide), so a decap position is also refused when
    # one of the decap's MET1 shapes (OBS, and the pin shapes apart from the rail
    # itself) comes closer than ICS55_DECAP_MET1_MARGIN to a routed MET1 shape:
    # signal wires, vias and patches, and the special (PDN) shapes other than
    # the followpin rails. Same-supply special shapes do not count against the
    # decap's own supply pin shapes.
    set layer_name MET1
    set margin [expr {round($::env(ICS55_DECAP_MET1_MARGIN) * $dbu)}]
    set obstacles [dict create] ;# row -> list {x1 y1 x2 y2 supply}  supply: "" | POWER | GROUND
    proc add_obstacle {x1 y1 x2 y2 supply} {
        global obstacles margin
        foreach i [rows_overlapping [expr {$y1 - $margin}] [expr {$y2 + $margin}]] {
            dict lappend obstacles $i [list $x1 $y1 $x2 $y2 $supply]
        }
    }
    proc via_boxes {via x y} {
        global layer_name
        set out [list]
        foreach b [$via getBoxes] {
            set l [$b getTechLayer]
            if { $l eq "NULL" || [$l getName] ne $layer_name } { continue }
            lappend out [list [expr {$x + [$b xMin]}] [expr {$y + [$b yMin]}] \
                [expr {$x + [$b xMax]}] [expr {$y + [$b yMax]}]]
        }
        return $out
    }
    set it [odb::dbWirePathItr]
    set path [odb::dbWirePath]
    set ps [odb::dbWirePathShape]
    set n_obs 0
    foreach net [$block getNets] {
        set st [$net getSigType]
        set supply ""
        if { $st eq "POWER" || $st eq "GROUND" } { set supply $st }
        set w [$net getWire]
        if { $w ne "NULL" } {
            $it begin $w
            while { [$it getNextPath $path] } {
                while { [$it getNextShape $ps] } {
                    set s [$ps cget -shape]
                    if { [$s isVia] } {
                        set v [$s getTechVia]
                        if { $v eq "NULL" } { set v [$s getVia] }
                        lassign [$s getViaXY] vx vy
                        foreach b [via_boxes $v $vx $vy] {
                            add_obstacle {*}$b ""
                            incr n_obs
                        }
                    } elseif { [[$s getTechLayer] getName] eq $layer_name } {
                        add_obstacle [$s xMin] [$s yMin] [$s xMax] [$s yMax] ""
                        incr n_obs
                    }
                }
            }
        }
        foreach sw [$net getSWires] {
            foreach sb [$sw getWires] {
                if { [$sb isVia] } {
                    set v [$sb getTechVia]
                    if { $v eq "NULL" } { set v [$sb getBlockVia] }
                    lassign [$sb getViaXY] vx vy
                    foreach b [via_boxes $v $vx $vy] {
                        add_obstacle {*}$b $supply
                        incr n_obs
                    }
                } elseif { [[$sb getTechLayer] getName] eq $layer_name } {
                    if { [$sb getWireShapeType] eq "FOLLOWPIN" } { continue }
                    add_obstacle [$sb xMin] [$sb yMin] [$sb xMax] [$sb yMax] $supply
                    incr n_obs
                }
            }
        }
    }
    puts "Routed $layer_name shapes considered: $n_obs"

    # keep-out shapes of a master in master coordinates: {x1 y1 x2 y2 supply}
    proc master_shapes {m} {
        global layer_name
        set w [$m getWidth]
        set h [$m getHeight]
        set out [list]
        foreach b [$m getObstructions] {
            set l [$b getTechLayer]
            if { $l eq "NULL" || [$l getName] ne $layer_name } { continue }
            lappend out [list [$b xMin] [$b yMin] [$b xMax] [$b yMax] ""]
        }
        foreach mt [$m getMTerms] {
            set st [$mt getSigType]
            set supply ""
            if { $st eq "POWER" || $st eq "GROUND" } { set supply $st }
            foreach mp [$mt getMPins] {
                foreach b [$mp getGeometry] {
                    set l [$b getTechLayer]
                    if { $l eq "NULL" || [$l getName] ne $layer_name } { continue }
                    # the rail itself (full width, on the cell edge) is the PDN rail
                    if { $supply ne "" && [$b xMin] <= 0 && [$b xMax] >= $w && \
                            ([$b yMin] <= 0 || [$b yMax] >= $h) } { continue }
                    lappend out [list [$b xMin] [$b yMin] [$b xMax] [$b yMax] $supply]
                }
            }
        }
        return $out
    }
    proc oriented {shape w h orient} {
        lassign $shape x1 y1 x2 y2 s
        switch -- $orient {
            R0 { return [list $x1 $y1 $x2 $y2 $s] }
            MX { return [list $x1 [expr {$h - $y2}] $x2 [expr {$h - $y1}] $s] }
            MY { return [list [expr {$w - $x2}] $y1 [expr {$w - $x1}] $y2 $s] }
            R180 { return [list [expr {$w - $x2}] [expr {$h - $y2}] [expr {$w - $x1}] [expr {$h - $y1}] $s] }
            default { error "unsupported row orientation $orient" }
        }
    }
    set n_geo 0
    for { set i 0 } { $i < [llength $rows] } { incr i } {
        if { ![dict exists $obstacles $i] } { continue }
        set cands [decaps_for_row $i]
        if { [llength $cands] == 0 } { continue }
        lassign [lindex $rows $i] x0 y0 sw n orient sname sh step
        if { $step <= 0 } { set step $sw }
        set obs [dict get $obstacles $i]
        foreach c $cands {
            lassign $c wsites m
            set mn [$m getName]
            set shapes [lmap s [master_shapes $m] {oriented $s [$m getWidth] [$m getHeight] $orient}]
            foreach o $obs {
                lassign $o ox1 oy1 ox2 oy2 osup
                foreach s $shapes {
                    lassign $s sx1 sy1 sx2 sy2 ssup
                    if { $ssup ne "" && $ssup eq $osup } { continue }
                    if { $y0 + $sy1 - $margin >= $oy2 || $y0 + $sy2 + $margin <= $oy1 } { continue }
                    # decap origin x = x0 + p * step; conflict when
                    #   x + sx1 - margin < ox2  and  x + sx2 + margin > ox1
                    set plo [expr {int(floor(double($ox1 - $margin - $sx2 - $x0) / $step)) + 1}]
                    set phi [expr {int(ceil(double($ox2 + $margin - $sx1 - $x0) / $step)) - 1}]
                    if { $plo < 0 } { set plo 0 }
                    if { $phi > $n - 1 } { set phi [expr {$n - 1}] }
                    for { set p $plo } { $p <= $phi } { incr p } {
                        if { ![dict exists $failed "$i $p $mn"] } {
                            dict set failed "$i $p $mn" 1
                            incr n_geo
                        }
                    }
                }
            }
        }
    }
    puts "Decap positions refused by the geometric prefilter: $n_geo"

    # --- Density (ICS55_DECAP_DENSITY_LAYERS) ---------------------------------
    # Per window and layer: the layer area of the cells in the rows plus the free
    # sites counted with the densest filler that fits the gap, over the row area.
    # A decap that lowers the density of a window is refused when that window
    # would end below MIN + margin.
    set dens_specs [list]
    set dens_min [dict create]
    set dens_on 0
    if { [info exists ::env(ICS55_DECAP_DENSITY_LAYERS)] && [info exists ::env(_ICS55_CELL_LAYER_AREAS)] } {
        foreach r $::env(ICS55_DECAP_DENSITY_LAYERS) {
            lassign [split $r ":"] spec mn
            lappend dens_specs $spec
            dict set dens_min $spec [expr {$mn + $::env(ICS55_DECAP_DENSITY_MARGIN)}]
        }
        set dens_on [expr {[llength $dens_specs] > 0}]
    }
    if { $dens_on } {
        set layer_area [dict create]
        set f [open $::env(_ICS55_CELL_LAYER_AREAS) r]
        while { [gets $f line] >= 0 } {
            lassign $line cn spec a
            dict set layer_area $cn $spec $a
        }
        close $f
        set dens_cache [dict create]
        # density per layer of a master: {spec d ...}
        proc master_density {m} {
            global dens_cache layer_area dens_specs dbu
            set n [$m getName]
            if { [dict exists $dens_cache $n] } { return [dict get $dens_cache $n] }
            set a [expr {double([$m getWidth]) * [$m getHeight] / $dbu / $dbu}]
            set out [dict create]
            foreach spec $dens_specs {
                set v 0.0
                if { [dict exists $layer_area $n $spec] } { set v [expr {[dict get $layer_area $n $spec] / $a}] }
                dict set out $spec $v
            }
            dict set dens_cache $n $out
            return $out
        }
        set dens_fillers [list]
        foreach m [masters_matching $::env(FILL_CELLS)] {
            lappend dens_fillers [list [$m getWidth] [master_density $m]]
        }
        # projected density of a free gap of width w (dbu)
        proc gap_density {w} {
            global dens_fillers dens_specs
            set out [dict create]
            foreach spec $dens_specs { dict set out $spec 0.0 }
            foreach fd $dens_fillers {
                lassign $fd fw d
                if { $fw > $w } { continue }
                foreach spec $dens_specs {
                    if { [dict get $d $spec] > [dict get $out $spec] } { dict set out $spec [dict get $d $spec] }
                }
            }
            return $out
        }
        set die [$block getDieArea]
        set win [expr {round($::env(ICS55_DECAP_DENSITY_WINDOW) * $dbu)}]
        set wstep [expr {round($::env(ICS55_DECAP_DENSITY_STEP) * $dbu)}]
        proc axis_windows {lo hi} {
            global win wstep
            if { $hi - $lo <= $win } { return [list [list $lo $hi]] }
            set out [list]
            for { set x $lo } { $x + $win < $hi } { incr x $wstep } { lappend out [list $x [expr {$x + $win}]] }
            lappend out [list [expr {$hi - $win}] $hi]
            return $out
        }
        set wx [axis_windows [$die xMin] [$die xMax]]
        set wy [axis_windows [$die yMin] [$die yMax]]
        proc ov {a1 a2 b1 b2} {
            set lo [expr {max($a1, $b1)}]
            set hi [expr {min($a2, $b2)}]
            return [expr {$hi > $lo ? $hi - $lo : 0}]
        }
        # windows a box overlaps: {ix iy overlap_area_dbu2}
        proc box_windows {x1 y1 x2 y2} {
            global wx wy
            set out [list]
            set ix 0
            foreach w $wx {
                lassign $w a b
                set ox [ov $x1 $x2 $a $b]
                if { $ox > 0 } {
                    set iy 0
                    foreach v $wy {
                        lassign $v c d
                        set oy [ov $y1 $y2 $c $d]
                        if { $oy > 0 } { lappend out [list $ix $iy [expr {double($ox) * $oy}]] }
                        incr iy
                    }
                }
                incr ix
            }
            return $out
        }
        set row_area [dict create]
        set proj [dict create]
        proc add_proj {x1 y1 x2 y2 d sign} {
            global proj dens_specs
            foreach o [box_windows $x1 $y1 $x2 $y2] {
                lassign $o ix iy a
                foreach spec $dens_specs {
                    if { ![dict exists $proj "$ix $iy $spec"] } { dict set proj "$ix $iy $spec" 0.0 }
                    dict set proj "$ix $iy $spec" [expr {[dict get $proj "$ix $iy $spec"] + $sign * $a * [dict get $d $spec]}]
                }
            }
        }
        for { set i 0 } { $i < [llength $rows] } { incr i } {
            lassign [lindex $rows $i] x0 y0 sw n o sname sh step
            if { $step <= 0 } { set step $sw }
            foreach o [box_windows $x0 $y0 [expr {$x0 + $n * $step}] [expr {$y0 + $sh}]] {
                lassign $o ix iy a
                if { ![dict exists $row_area "$ix $iy"] } { dict set row_area "$ix $iy" 0.0 }
                dict set row_area "$ix $iy" [expr {[dict get $row_area "$ix $iy"] + $a}]
            }
            foreach iv [free_intervals $i] {
                lassign $iv a b
                add_proj [expr {$x0 + $a * $step}] $y0 [expr {$x0 + $b * $step}] [expr {$y0 + $sh}] \
                    [gap_density [expr {($b - $a) * $step}]] 1
            }
        }
        foreach inst [$block getInsts] {
            set st [$inst getPlacementStatus]
            if { $st eq "NONE" || $st eq "UNPLACED" } { continue }
            set m [$inst getMaster]
            if { [$m isBlock] || [$m isPad] } { continue }
            set bb [$inst getBBox]
            add_proj [$bb xMin] [$bb yMin] [$bb xMax] [$bb yMax] [master_density $m] 1
        }
        # 1 if replacing gap density dg by master m on box keeps every window it lowers
        # at or above the minimum
        proc density_ok {m dg x1 y1 x2 y2} {
            global proj row_area dens_specs dens_min
            set d [master_density $m]
            foreach o [box_windows $x1 $y1 $x2 $y2] {
                lassign $o ix iy a
                set ra [dict get $row_area "$ix $iy"]
                if { $ra <= 0 } { continue }
                foreach spec $dens_specs {
                    set delta [expr {$a * ([dict get $d $spec] - [dict get $dg $spec])}]
                    if { $delta >= 0 } { continue }
                    if { ([dict get $proj "$ix $iy $spec"] + $delta) / $ra < [dict get $dens_min $spec] } { return 0 }
                }
            }
            return 1
        }
        proc lowest_density {} {
            global proj row_area
            set lowest [dict create]
            dict for {k v} $proj {
                lassign $k ix iy spec
                set ra [dict get $row_area "$ix $iy"]
                if { $ra <= 0 } { continue }
                set dd [format %.4f [expr {$v / $ra}]]
                if { ![dict exists $lowest $spec] || $dd < [dict get $lowest $spec] } { dict set lowest $spec $dd }
            }
            return $lowest
        }
        puts "Density of the row area before decaps (lowest window, free sites as fillers): [lowest_density]"
        set n_dens 0
    }

    set placed [dict create]   ;# inst name -> {row a nsites x1 y1 x2 y2}
    set placed_by_row [dict create]
    set serial 0
    set max_rounds 40
    for { set r 0 } { $r < $max_rounds } { incr r } {
        set new [list]
        for { set i 0 } { $i < [llength $rows] } { incr i } {
            set cands [decaps_for_row $i]
            if { [llength $cands] == 0 } { continue }
            lassign [lindex $rows $i] x0 y0 sw n orient sname sh step
            if { $step <= 0 } { set step $sw }
            foreach iv [free_intervals $i] {
                lassign $iv a b
                set p $a
                while { $p < $b } {
                    set done 0
                    foreach c $cands {
                        lassign $c w m
                        if { $p + $w > $b } { continue }
                        set mn [$m getName]
                        if { [dict exists $failed "$i $p $mn"] } { continue }
                        set x [expr {$x0 + $p * $step}]
                        set reserve [list]
                        set blocked 0
                        if { [dict exists $keepout $mn] } {
                            foreach k [dict get $keepout $mn] {
                                lassign $k ke kd
                                if { $ke eq "left" || $ke eq "right" } {
                                    if { $orient eq "MY" || $orient eq "R180" } {
                                        set ke [expr {$ke eq "left" ? "right" : "left"}]
                                    }
                                    set ns [expr {int(ceil(double($kd) / $step))}]
                                    if { $ke eq "left" } {
                                        set ha [expr {$p - $ns}]
                                        set hb $p
                                    } else {
                                        set ha [expr {$p + $w}]
                                        set hb [expr {$p + $w + $ns}]
                                    }
                                    if { [dict exists $cells $i] && [intervals_overlap [dict get $cells $i] $ha $hb] } {
                                        set blocked 1
                                    }
                                    continue
                                }
                                foreach jab [keepout_sites $i $x $m $orient $k] {
                                    lassign $jab j ja jb
                                    if { [dict exists $solid $j] && [intervals_overlap [dict get $solid $j] $ja $jb] } {
                                        set blocked 1
                                    }
                                    lappend reserve $jab
                                }
                            }
                        }
                        if { $blocked } { continue }
                        if { $dens_on } {
                            set dg [gap_density [expr {($b - $a) * $step}]]
                            set bx2 [expr {$x + [$m getWidth]}]
                            set by2 [expr {$y0 + [$m getHeight]}]
                            if { ![density_ok $m $dg $x $y0 $bx2 $by2] } { incr n_dens; continue }
                            add_proj $x $y0 $bx2 $by2 $dg -1
                            add_proj $x $y0 $bx2 $by2 [master_density $m] 1
                        }
                        set name "ICS55_DECAP_${serial}"
                        incr serial
                        while { [$block findInst $name] ne "NULL" } {
                            set name "ICS55_DECAP_${serial}"
                            incr serial
                        }
                        set inst [odb::dbInst_create $block $m $name]
                        $inst setOrient $orient
                        $inst setLocation $x $y0
                        $inst setPlacementStatus FIRM
                        set bb [$inst getBBox]
                        set dgap ""
                        if { $dens_on } { set dgap $dg }
                        dict set placed $name [list $i $p $w [$bb xMin] [$bb yMin] [$bb xMax] [$bb yMax] $mn $dgap]
                        dict lappend placed_by_row $i $name
                        dict lappend occ $i [list $p [expr {$p + $w}]]
                        dict lappend solid $i [list $p [expr {$p + $w}]]
                        foreach jab $reserve {
                            lassign $jab j ja jb
                            dict lappend occ $j [list $ja $jb]
                        }
                        lappend new $name
                        set p [expr {$p + $w}]
                        set done 1
                        break
                    }
                    if { !$done } { incr p }
                }
            }
        }
        if { [llength $new] == 0 } { break }
        global_connect
        set markers [run_check]
        # attribute new markers to the decaps they touch
        set bad [dict create]
        set n_new_markers 0
        foreach mk $markers {
            if { [dict exists $base_set $mk] } { continue }
            incr n_new_markers
            lassign $mk type mx1 my1 mx2 my2 layer srcs
            foreach src $srcs {
                set name [string range $src 5 end]
                if { [dict exists $placed $name] } { dict set bad $name 1 }
            }
            foreach i [rows_overlapping [expr {$my1 - 1}] [expr {$my2 + 1}]] {
                if { ![dict exists $placed_by_row $i] } { continue }
                foreach name [dict get $placed_by_row $i] {
                    lassign [dict get $placed $name] ri rp rw x1 y1 x2 y2
                    if { $x1 <= $mx2 && $mx1 <= $x2 && $y1 <= $my2 && $my1 <= $y2 } {
                        dict set bad $name 1
                    }
                }
            }
        }
        puts "Decap round [expr {$r + 1}]: [llength $new] placed, $n_new_markers new marker(s), [dict size $bad] decap(s) removed"
        if { [dict size $bad] == 0 } { break }
        foreach name [dict keys $bad] {
            lassign [dict get $placed $name] i p w x1 y1 x2 y2 mn dgap
            dict set failed "$i $p $mn" 1
            if { $dens_on } {
                set m [[$block findInst $name] getMaster]
                add_proj $x1 $y1 $x2 $y2 [master_density $m] -1
                add_proj $x1 $y1 $x2 $y2 $dgap 1
            }
            odb::dbInst_destroy [$block findInst $name]
            dict unset placed $name
            set l [dict get $placed_by_row $i]
            set k [lsearch -exact $l $name]
            dict set placed_by_row $i [lreplace $l $k $k]
            set l [dict get $occ $i]
            set k [lsearch -exact $l [list $p [expr {$p + $w}]]]
            dict set occ $i [lreplace $l $k $k]
        }
    }
    if { $dens_on } {
        puts "Decap positions refused for density: $n_dens"
        puts "Density of the row area after decaps (lowest window, free sites as fillers): [lowest_density]"
    }
    if { $r == $max_rounds } {
        # a last check without new placements so nothing unchecked stays
        global_connect
        set markers [run_check]
        set left 0
        foreach mk $markers {
            if { ![dict exists $base_set $mk] } { incr left }
        }
        if { $left } {
            puts stderr "\[ERROR\] decap insertion did not converge in $max_rounds rounds ($left new marker(s))"
            exit 1
        }
    }
}

# --- Fillers ------------------------------------------------------------------
set fill_list [list]
foreach pattern $::env(FILL_CELLS) {
    lappend fill_list [string map {' {}} $pattern]
}
puts $fill_list
filler_placement $fill_list

# --- Coverage -----------------------------------------------------------------
set decap_area 0
set decap_count [dict size $placed]
dict for {name v} $placed {
    lassign $v i p w x1 y1 x2 y2
    set decap_area [expr {$decap_area + double($x2 - $x1) * ($y2 - $y1)}]
}
set fill_masters [dict create]
foreach m [masters_matching $fill_list] { dict set fill_masters [$m getName] 1 }
set fill_area 0
foreach inst [$block getInsts] {
    if { [dict exists $fill_masters [[$inst getMaster] getName]] } {
        set bb [$inst getBBox]
        set fill_area [expr {$fill_area + double([$bb getDX]) * [$bb getDY]}]
    }
}
set decap_um2 [expr {$decap_area / $dbu / $dbu}]
set fill_um2 [expr {$fill_area / $dbu / $dbu}]
set frac 0
if { $decap_um2 + $fill_um2 > 0 } {
    set frac [expr {$decap_um2 / ($decap_um2 + $fill_um2)}]
}
puts [format "Decaps: %d cells, %.2f um^2; fillers %.2f um^2; decap share of the filled area %.1f %%" \
    $decap_count $decap_um2 $fill_um2 [expr {100 * $frac}]]
write_metric_int "design__instance__count__decap" $decap_count
write_metric_num "design__instance__area__decap" $decap_um2
write_metric_num "design__instance__area__filler" $fill_um2

write_views
