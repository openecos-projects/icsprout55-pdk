#!/bin/bash

# demo_chip with the vendor IO IC055L_GPIO3P3V_CDG. Run demo_counter first (its final views are the macro).
# PDK_ROOT: the repository, PDK: the installed PDK of `make openpdk` (<PDK_ROOT>/ics55)
export PDK_ROOT=${PDK_ROOT:-$(realpath ${PWD}/../..)}
export PDK=${PDK:-ics55}
# PDK LibreLane plugin (ICS55.KLayoutLVS step)
export PYTHONPATH=$PDK_ROOT/$PDK/libs.tech/librelane${PYTHONPATH:+:$PYTHONPATH}
librelane --pdk $PDK --pad IC055L_GPIO3P3V_CDG config.yaml --run-tag vendor_io --manual-pdk --overwrite

# For debugging in openroad
# librelane --pdk $PDK --pad IC055L_GPIO3P3V_CDG config.yaml --run-tag vendor_io --manual-pdk --flow OpenInOpenROAD
