# Build the community OpenPDK tree from the release unpacked at the repository root.
# Keep the generated libraries and tools under community/. The parent PDK is read-only.
.DEFAULT_GOAL := openpdk
PDK_NAME ?= ics55
OPENPDKS_INSTALL_DIR ?= $(CURDIR)/$(PDK_NAME)

# Install the five corners used by the flow, or all NLDM corners with STD_LIBERTY=all.
STD_LIBERTY ?= used
STD_VARIANTS := SVT HVT LVT
LIBERTY_CORNERS := tt_v1p2_25c ss_v1p08_125c ss_v1p08_-40c ff_v1p32_-40c ff_v1p32_125c

# Check for release inputs before creating the installation. The community IP tree
# contains generated cells and fill patterns, not the unpacked vendor libraries.
STD_DIRS := $(addprefix ../IP/STD_cell/ICsprout55_SC9T_BASIC_,$(STD_VARIANTS))
RELEASE_DIRS := ../IP/IO/gds $(addsuffix /gds,$(STD_DIRS)) $(addsuffix /liberty,$(STD_DIRS))

$(OPENPDKS_INSTALL_DIR)/checkpoint: Makefile
	@set -eu; \
	for dir in $(RELEASE_DIRS); do \
	    test -d "$$dir" || { echo "Missing $$dir. Run make unzip at the repository root first." >&2; exit 1; }; \
	done
	mkdir -p "$(OPENPDKS_INSTALL_DIR)/libs.tech" "$(OPENPDKS_INSTALL_DIR)/libs.ref"
	cp -r ../prtech "$(OPENPDKS_INSTALL_DIR)/libs.ref/"
	$(MAKE) install-std install-generated install-vendor-io
	set -e; for t in klayout librelane magic netgen kpex xschem; do cp -r tech/$$t "$(OPENPDKS_INSTALL_DIR)/libs.tech/"; done
	set -e; for t in ngspice vacask; do cp -r model/$$t "$(OPENPDKS_INSTALL_DIR)/libs.tech/"; done
	find "$(OPENPDKS_INSTALL_DIR)" -name __pycache__ -prune -exec rm -rf {} +
	touch "$@"

# Public 9-track libraries ICsprout55_9T{S,H,L}VT_basic (every cell has the well bias pins VNW / VPW)
install-std:
	@set -eu; \
	for vt in $(STD_VARIANTS); do \
		src="../IP/STD_cell/ICsprout55_SC9T_BASIC_$$vt"; \
		lib="ICsprout55_9T$${vt}_basic"; \
		lib_base="$${lib%_basic}"; \
		dst="$(OPENPDKS_INSTALL_DIR)/libs.ref/$$lib"; \
		echo "[install-std] $$lib"; \
		mkdir -p "$$dst/cdl" "$$dst/spice" "$$dst/liberty" "$$dst/gds"; \
		for view in lef verilog cell_list; do mkdir -p "$$dst/$$view"; cp "$$src/$$view"/* "$$dst/$$view/"; done; \
		cp "$$src/gds"/* "$$dst/gds/"; \
		python3 tech/scripts/lef_implants.py "$$dst/lef/$$lib.lef" "$$dst/lef/$$lib.lef"; \
		if [ "$(STD_LIBERTY)" = all ]; then \
			cp "$$src"/liberty/*_nldm.lib "$$dst/liberty/"; \
		else \
			for corner in $(LIBERTY_CORNERS); do \
				cp "$$src/liberty/$${lib_base}_$${corner}_basic_nldm.lib" "$$dst/liberty/"; \
			done; \
		fi; \
		python3 tech/scripts/cdl_convert.py "$$src/cdl/$$lib.cdl" "$$dst/cdl/$$lib.cdl"; \
		python3 tech/scripts/cdl_to_spice.py "$$src/cdl/$$lib.cdl" "$$dst/spice/$$lib.spice"; \
		python3 tech/scripts/lvs_netlist.py "$$dst/spice/$$lib.spice" "$$dst/spice/$${lib}_lvs.spice" --tie-pins VNW=VDD,VPW=VSS; \
	done
	$(MAKE) install-filldens FILLDENS_LIBS="ICsprout55_9TSVT_basic ICsprout55_9THVT_basic ICsprout55_9TLVT_basic"

# Generated libraries: standard cells ics55t9 / ics55t7 (IP/STD_cell/) and the IO cells ics55io (IP/IO/).
# Used as delivered (GDS and liberty are committed gzipped); added: the netgen reference netlist.
install-generated:
	@set -eu; \
	for entry in IP/STD_cell/ics55t9 IP/STD_cell/ics55t7 IP/IO/ics55io; do \
		lib=$$(basename $$entry); dst="$(OPENPDKS_INSTALL_DIR)/libs.ref/$$lib"; \
		echo "[install-generated] $$lib"; \
		mkdir -p "$$dst"; \
		for view in gds lef liberty verilog cdl spice doc cell_list README.md; do cp -r "$$entry/$$view" "$$dst/"; done; \
		find "$$dst/gds" "$$dst/liberty" -name '*.gz' -exec gunzip -f {} +; \
		python3 tech/scripts/lvs_netlist.py "$$dst/spice/$$lib.spice" "$$dst/spice/$${lib}_lvs.spice"; \
	done
	$(MAKE) install-filldens FILLDENS_LIBS="ics55t9 ics55t7"

# Density filler cells FILLDENS{4..64} of the standard cell libraries (field poly + floating well-type AA, no
# devices; committed in IP/STD_cell/<lib>/filldens, made by density_fill9.py of icsprout55-openpdk): own GDS / LEF /
# CDL / netgen spice, added to the CELL_* views and FILL_CELLS by tech/librelane/config.tcl.
install-filldens:
	@set -eu; \
	for lib in $(FILLDENS_LIBS); do \
		case $$lib in ICsprout55_9T*VT_basic) v=$${lib#ICsprout55_9T}; v=$${v%VT_basic}VT; d=ICsprout55_SC9T_BASIC_$$v;; *) d=$$lib;; esac; src="IP/STD_cell/$$d/filldens"; dst="$(OPENPDKS_INSTALL_DIR)/libs.ref/$$lib"; \
		echo "[install-filldens] $$lib"; \
		mkdir -p "$$dst/gds" "$$dst/lef" "$$dst/cdl" "$$dst/spice"; \
		cp "$$src/$${lib}_filldens.gds" "$$dst/gds/"; \
		cp "$$src/$${lib}_filldens.lef" "$$dst/lef/"; \
		cp "$$src/$${lib}_filldens.cdl" "$$dst/cdl/"; \
		cp "$$src/$${lib}_filldens.spice" "$$dst/spice/"; \
	done

# Vendor v2 IO library IC055L_GPIO3P3V_CDG and its bond pads (LEF made COVER with a top layer pin for OpenROAD place_bondpad, tech/scripts/pad_lef.py): for place and route (--pad IC055L_GPIO3P3V_CDG). Its GDS has
# no active / gate poly layers, so LVS and the front-end DRC cannot look inside the IO cells: the config sets them up as
# black boxes at signoff (tech/librelane/IC055L_GPIO3P3V_CDG/config.tcl). The default IO library is ics55io.
install-vendor-io:
	@set -eu; \
	src=../IP/IO; dst="$(OPENPDKS_INSTALL_DIR)/libs.ref/IC055L_GPIO3P3V_CDG"; \
	echo "[install-vendor-io] IC055L_GPIO3P3V_CDG"; \
	mkdir -p "$$dst/gds" "$$dst/spice"; \
	for view in cdl cell_list lef liberty verilog; do mkdir -p "$$dst/$$view"; cp "$$src/$$view"/* "$$dst/$$view/"; done; \
	cp "$$src"/gds/*.gds "$$dst/gds/"; \
	for f in "$$dst"/gds/*.gds; do python3 tech/scripts/gds_order.py "$$f" "$$f"; done; \
	python3 tech/scripts/pad_lef.py "$$src/lef/IC055L_PAD_1P6M_5IM_T4M2.lef" "$$dst/lef/IC055L_PAD_1P6M_5IM_T4M2.lef"; \
	python3 tech/scripts/cdl_convert.py "$$src/cdl/IC055L_GPIO3P3V_CDG.cdl" "$$dst/cdl/IC055L_GPIO3P3V_CDG.cdl" \
		--lef "$$dst/lef/IC055L_GPIO3P3V_CDG_6M.lef" --lef "$$dst/lef/IC055L_PAD_1P6M_5IM_T4M2.lef"; \
	python3 tech/scripts/io_verilog.py "$$dst/lef/IC055L_GPIO3P3V_CDG_6M.lef" "$$dst/verilog/IC055L_GPIO3P3V_CDG_openpdk.v"; \
	python3 tech/scripts/cdl_to_spice.py "$$dst/cdl/IC055L_GPIO3P3V_CDG.cdl" "$$dst/spice/IC055L_GPIO3P3V_CDG.spice"; \
	python3 tech/scripts/lvs_netlist.py "$$dst/spice/IC055L_GPIO3P3V_CDG.spice" "$$dst/spice/IC055L_GPIO3P3V_CDG_lvs.spice"

openpdk: $(OPENPDKS_INSTALL_DIR)/checkpoint

clean-openpdk:
	rm -rf -- "$(OPENPDKS_INSTALL_DIR)"

.PHONY: openpdk clean-openpdk install-std install-generated install-vendor-io install-filldens
