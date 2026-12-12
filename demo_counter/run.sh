#!/bin/bash

# Just to put an example of how to run librelane with the icsprout55 PDK
export PDK_ROOT=${PDK_ROOT:-$(realpath ${PWD}/../)}
export PDK=${PDK:-icsprout55}
# PDK LibreLane plugin (ICS55.KLayoutLVS step)
export PYTHONPATH=$PDK_ROOT/$PDK/libs.tech/librelane${PYTHONPATH:+:$PYTHONPATH}
librelane --pdk $PDK config.json --run-tag debug_ics --manual-pdk --overwrite

# Other standard cells (see "Standard cells" in the README): the other Vt flavours of the vendor 9-track
# (the default is ICsprout55_9TSVT_basic), or our own generated libraries (stdcell_gen/):
# librelane --pdk icsprout55 --scl ICsprout55_9TLVT_basic config.json --run-tag debug_ics_lvt --manual-pdk --overwrite
# librelane --pdk icsprout55 --scl ics55t9 config.json --run-tag debug_ics55t9 --manual-pdk --overwrite
# librelane --pdk icsprout55 --scl ics55t7 config.json --run-tag debug_ics55t7 --manual-pdk --overwrite

# To contrast with the IHP PDK, you can run the following command:
# librelane --pdk ihp-sg13g2 config.json --run-tag debug_ihp
