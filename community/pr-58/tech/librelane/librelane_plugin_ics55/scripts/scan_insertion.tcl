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

# ICS55.ScanInsertion: scan flip-flops and scan chains (see scan_replace.tcl).
source $::env(SCRIPTS_DIR)/openroad/common/io.tcl
read_current_odb

set dft_args [list \
    -scan_enable_name_pattern $::env(ICS55_SCAN_ENABLE_PATTERN) \
    -scan_in_name_pattern $::env(ICS55_SCAN_IN_PATTERN) \
    -scan_out_name_pattern $::env(ICS55_SCAN_OUT_PATTERN)]
if { [info exists ::env(ICS55_SCAN_CHAINS)] } {
    lappend dft_args -max_chains $::env(ICS55_SCAN_CHAINS)
}
log_cmd set_dft_config {*}$dft_args

source [file dirname [file normalize [info script]]]/scan_replace.tcl
ics55_scan_replace

report_dft_plan -verbose
execute_dft_plan

# OpenROAD marks the new ports and nets USE SCAN. Magic does not know that use and
# writes "USE  ;" into the design's LEF, which the LEF reader then rejects.
set block [ord::get_db_block]
foreach object [concat [$block getBTerms] [$block getNets]] {
    if { [$object getSigType] eq "SCAN" } {
        $object setSigType SIGNAL
    }
}

write_views
