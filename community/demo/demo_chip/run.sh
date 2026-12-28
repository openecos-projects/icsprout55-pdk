#!/bin/bash

# Just to put an example of how to run librelane with the icsprout55 PDK
# PDK_ROOT: the repository, PDK: the installed PDK of `make openpdk` (<PDK_ROOT>/ics55)
export PDK_ROOT=${PDK_ROOT:-$(realpath ${PWD}/../..)}
export PDK=${PDK:-ics55}
# PDK LibreLane plugin (ICS55.KLayoutLVS step)
export PYTHONPATH=$PDK_ROOT/$PDK/libs.tech/librelane${PYTHONPATH:+:$PYTHONPATH}
librelane --pdk $PDK --pad ics55io config.yaml --run-tag ics55io --manual-pdk --overwrite

# For debugging in openroad
# librelane --pdk $PDK config.yaml --run-tag ics55io --manual-pdk --flow OpenInOpenROAD
