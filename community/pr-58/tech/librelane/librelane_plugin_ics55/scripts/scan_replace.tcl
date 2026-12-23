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

# ics55_scan_replace: OpenROAD scan_replace, then every flip-flop is checked and
# corrected to the scan version of the very cell it was: <name> -> S<name> (vendor
# naming, DFFSNQX1_9TSVT -> SDFFSNQX1_9TSVT).
#
# scan_replace picks the scan cell by itself and is not safe with these libraries:
# it replaces the asynchronous set flop DFFSNQ with SDFFKSNQ, whose set is
# synchronous (OpenROAD 26Q3). set_dont_use does not keep it from doing that.
# The simulated circuit differs, DRC and LVS do not notice.

proc ics55_flop_masters {} {
    set result [dict create]
    foreach inst [[ord::get_db_block] getInsts] {
        set name [[$inst getMaster] getName]
        if { [regexp {^S?DFF} $name] } {
            dict set result [$inst getName] $name
        }
    }
    return $result
}

proc ics55_scan_replace {} {
    set before [ics55_flop_masters]
    scan_replace
    set db [ord::get_db]
    set corrected 0
    set scanned 0
    set failed [list]
    dict for {inst_name old} $before {
        set inst [[ord::get_db_block] findInst $inst_name]
        set now [[$inst getMaster] getName]
        # already a scan flop (instantiated by the design): must be left as it was
        set want [expr { [string match SDFF* $old] ? $old : "S$old" }]
        if { $now ne $want } {
            set master [$db findMaster $want]
            if { $master eq "NULL" || ![$inst swapMaster $master] } {
                lappend failed "$inst_name: $old is now $now, cannot make it $want"
                continue
            }
            incr corrected
        }
        incr scanned
    }
    puts "\[INFO\] scan replacement: [dict size $before] flip-flops, $scanned scan flip-flops, $corrected corrected after scan_replace"
    if { [llength $failed] } {
        puts "\[ERROR\] flip-flops without their scan version:\n  [join $failed \n\ \ ]"
        exit 1
    }
    puts "%OL_METRIC_I design__instance__count__scan $scanned"
    puts "%OL_METRIC_I design__instance__count__scan_corrected $corrected"
}
