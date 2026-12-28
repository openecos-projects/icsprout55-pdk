# Large IP views are distributed as Release archives.
ORGS_NAME := openecos-projects
REPO_NAME := icsprout55-pdk

PROXY_URL ?= https://gh-proxy.org/
PROXY_USE ?= false
TOOL ?= curl
BZIP2_TOOL ?= bzip2

# Pin the Release assets for this 9T source tree.
RELEASE_TAG ?= v2-2026.10.28
ifeq ($(RELEASE_TAG),latest)
RELEASE_BASE_URL ?= https://github.com/$(ORGS_NAME)/$(REPO_NAME)/releases/latest/download
else
RELEASE_BASE_URL ?= https://github.com/$(ORGS_NAME)/$(REPO_NAME)/releases/download/$(RELEASE_TAG)
endif

STD_VARIANTS := HVT LVT SVT
STD_LIBRARIES := $(addprefix ICsprout55_SC9T_BASIC_,$(STD_VARIANTS))
RELEASE_FILE_LIB := $(foreach lib,$(STD_LIBRARIES),$(lib)_liberty_nldm.tar.bz2)
RELEASE_FILE_GDS_STD := $(addsuffix _gds.tar.bz2,$(STD_LIBRARIES))
RELEASE_FILE_GDS_IO := ICsprout_55LLULP1225_IO_0901_gds.tar.bz2
RELEASE_FILE := $(RELEASE_FILE_LIB) $(RELEASE_FILE_GDS_STD) $(RELEASE_FILE_GDS_IO)
CCS_LIB_PARTS := ccs_ff ccs_ss ccs_tt
CCS_LIB_ARCHIVE := $(foreach lib,$(STD_LIBRARIES),$(foreach part,$(CCS_LIB_PARTS),$(lib)_liberty_$(part).tar.bz2))
DOC_ARCHIVE := v2-docs.tar.bz2
MANAGED_DIRS := $(foreach lib,$(STD_LIBRARIES),IP/STD_cell/$(lib)/liberty IP/STD_cell/$(lib)/gds) IP/IO/gds

SHA256_DIR := sha256

.DEFAULT_GOAL := unzip
.PHONY: download verify unzip download-docs verify-docs docs download-ccs-libs verify-ccs-libs ccs-libs clean-bz2 clean-dir openpdk clean-openpdk

$(RELEASE_FILE) $(DOC_ARCHIVE) $(CCS_LIB_ARCHIVE):
	@echo "[download] $(RELEASE_TAG): $@"
	@set -eu; \
	url="$(RELEASE_BASE_URL)/$@"; \
	if [ "$(PROXY_USE)" = "true" ]; then url="$(PROXY_URL)$$url"; fi; \
	if [ "$(TOOL)" = "wget" ]; then \
		wget --no-verbose --tries=3 --timeout=30 -O "$@.part" "$$url"; \
	else \
		curl --fail --location --silent --show-error --retry 3 --connect-timeout 30 -o "$@.part" "$$url"; \
	fi || { rm -f "$@.part"; exit 1; }; \
	mv "$@.part" "$@"

download: $(RELEASE_FILE)

verify: download
	@sha256sum --check $(SHA256_DIR)/release-assets.sha256

# Extract and verify every archive before replacing the installed views.
unzip: verify
	@set -eu; \
	stage=$$(mktemp -d .release-unzip.XXXXXX); \
	trap 'rm -rf "$$stage"' 0; \
	trap 'exit 1' 1 2 15; \
	for vt in $(STD_VARIANTS); do \
		base="ICsprout55_SC9T_BASIC_$$vt"; \
		target="$$stage/IP/STD_cell/$$base"; \
		mkdir -p "$$target"; \
		archive=$$(printf '%s_liberty_nldm.tar.bz2' "$$base"); \
		echo "[unzip] $$archive"; \
		tar --use-compress-program="$(BZIP2_TOOL)" -xf "$$archive" -C "$$target"; \
		tar --use-compress-program="$(BZIP2_TOOL)" -xf "$$base"_gds.tar.bz2 -C "$$target"; \
	done; \
	mkdir -p "$$stage/IP/IO"; \
	tar --use-compress-program="$(BZIP2_TOOL)" -xf "$(RELEASE_FILE_GDS_IO)" -C "$$stage/IP/IO"; \
	(cd "$$stage" && sha256sum --check "$(CURDIR)/$(SHA256_DIR)/release-files.sha256"); \
	for target in $(MANAGED_DIRS); do \
		mkdir -p "$$(dirname "$$target")"; \
		rm -rf "$$target"; \
		mv "$$stage/$$target" "$$target"; \
	done
	@$(MAKE) --no-print-directory clean-bz2
	@echo "[unzip] complete: $(RELEASE_TAG)"

# CCS liberty files are optional and are not dependencies of download or unzip.
download-ccs-libs: $(CCS_LIB_ARCHIVE)

verify-ccs-libs: download-ccs-libs
	@sha256sum --check $(SHA256_DIR)/release-ccs-lib-archives.sha256

ccs-libs: verify-ccs-libs
	@set -eu; \
	stage=$$(mktemp -d .release-ccs-libs.XXXXXX); \
	trap 'rm -rf "$$stage"' 0; \
	trap 'exit 1' 1 2 15; \
	for vt in $(STD_VARIANTS); do \
		base="ICsprout55_SC9T_BASIC_$$vt"; \
		target="$$stage/IP/STD_cell/$$base"; \
		mkdir -p "$$target"; \
		for part in $(CCS_LIB_PARTS); do \
			archive=$$(printf '%s_liberty_%s.tar.bz2' "$$base" "$$part"); \
			echo "[unzip] $$archive"; \
			tar --use-compress-program="$(BZIP2_TOOL)" -xf "$$archive" -C "$$target"; \
		done; \
	done; \
	(cd "$$stage" && sha256sum --check "$(CURDIR)/$(SHA256_DIR)/release-ccs-lib-files.sha256"); \
	while read -r checksum path; do \
		mkdir -p "$$(dirname "$$path")"; \
		mv -- "$$stage/$$path" "$$path"; \
	done < $(SHA256_DIR)/release-ccs-lib-files.sha256
	@rm -f -- $(CCS_LIB_ARCHIVE) $(addsuffix .part,$(CCS_LIB_ARCHIVE))
	@echo "[ccs-lib] complete: $(RELEASE_TAG)"

# PDF manuals are optional and are not dependencies of download or unzip.
download-docs: $(DOC_ARCHIVE)

verify-docs: download-docs
	@sha256sum --check $(SHA256_DIR)/release-docs.sha256

docs: verify-docs
	@set -eu; \
	stage=$$(mktemp -d .release-docs.XXXXXX); \
	trap 'rm -rf "$$stage"' 0; \
	trap 'exit 1' 1 2 15; \
	tar --use-compress-program="$(BZIP2_TOOL)" -xf "$(DOC_ARCHIVE)" -C "$$stage"; \
	(cd "$$stage" && sha256sum --check "$(CURDIR)/$(SHA256_DIR)/release-doc-files.sha256"); \
	while read -r checksum path; do \
		mkdir -p "$$(dirname "$$path")"; \
		mv -- "$$stage/$$path" "$$path"; \
	done < $(SHA256_DIR)/release-doc-files.sha256
	@rm -f -- "$(DOC_ARCHIVE)" "$(DOC_ARCHIVE).part"
	@echo "[docs] complete: $(RELEASE_TAG)"

clean-bz2:
	@rm -f -- $(RELEASE_FILE) $(addsuffix .part,$(RELEASE_FILE))

clean-dir:
	@rm -rf -- $(MANAGED_DIRS)

# =============================================================================
# Open tool flow (LibreLane, KLayout, Magic, netgen, ngspice, VACASK): make openpdk
# =============================================================================
# Builds an OpenPDK-style tree in $(OPENPDKS_INSTALL_DIR) (default ./ics55; PDK=$(PDK_NAME), PDK_ROOT=<this
# repository>) from the v2 vendor views (make open-unzip runs first), the generated libraries (IP/STD_cell, IP/IO)
# and the open tool views of this repository (tech/ -> libs.tech, model/{ngspice,vacask} -> libs.tech, cells -> libs.ref).
# Same steps as install.sh of icsprout55-openpdk.
# Everything is installed; the flow picks per design: --scl ICsprout55_9TSVT_basic (default) | ics55t9 | ics55t7,
# --pad ics55io (default, generated) | IC055L_GPIO3P3V_CDG (vendor v2, black-box signoff, see install-vendor-io).
PDK_NAME ?= ics55
OPENPDKS_INSTALL_DIR ?= $(abspath .)/$(PDK_NAME)

# Liberty corners of the 9-track libraries to install (tech/librelane/config.tcl STA_CORNERS). The release has
# 16 corners per library; STD_LIBERTY=all installs every NLDM corner instead.
STD_LIBERTY ?= used
LIBERTY_CORNERS := tt_v1p2_25c ss_v1p08_125c ss_v1p08_-40c ff_v1p32_-40c ff_v1p32_125c

# The install needs the NLDM liberty and the GDS archives only (`make unzip` also fetches the CCS liberty, which is
# far bigger); they are checked against sha256/release-assets.sha256 and extracted into the same IP/ directories.
OPEN_ARCHIVES := $(foreach lib,$(STD_LIBRARIES),$(lib)_liberty_nldm.tar.bz2 $(lib)_gds.tar.bz2) $(RELEASE_FILE_GDS_IO)
UNZIPPED := $(foreach lib,$(STD_LIBRARIES),IP/STD_cell/$(lib)/gds IP/STD_cell/$(lib)/liberty/.nldm) IP/IO/gds

open-unzip: $(OPEN_ARCHIVES)
	@set -eu; \
	for a in $(OPEN_ARCHIVES); do awk -v n="$$a" '$$2 == n' $(SHA256_DIR)/release-assets.sha256 | sha256sum --check --quiet; done; \
	for lib in $(STD_LIBRARIES); do \
		t=IP/STD_cell/$$lib; mkdir -p $$t; \
		tar --use-compress-program="$(BZIP2_TOOL)" -xf $${lib}_liberty_nldm.tar.bz2 -C $$t; \
		tar --use-compress-program="$(BZIP2_TOOL)" -xf $${lib}_gds.tar.bz2 -C $$t; \
		mkdir -p $$t/liberty; touch $$t/liberty/.nldm; \
	done; \
	tar --use-compress-program="$(BZIP2_TOOL)" -xf $(RELEASE_FILE_GDS_IO) -C IP/IO
	@rm -f -- $(OPEN_ARCHIVES)

$(UNZIPPED):
	$(MAKE) open-unzip

$(OPENPDKS_INSTALL_DIR)/checkpoint: $(UNZIPPED)
	rm -rf $(OPENPDKS_INSTALL_DIR)
	mkdir -p $(OPENPDKS_INSTALL_DIR)/libs.tech $(OPENPDKS_INSTALL_DIR)/libs.ref
	cp -r prtech $(OPENPDKS_INSTALL_DIR)/libs.ref/
	$(MAKE) install-std install-generated install-vendor-io
	for t in klayout librelane magic netgen kpex xschem; do cp -r tech/$$t $(OPENPDKS_INSTALL_DIR)/libs.tech/; done
	for t in ngspice vacask; do cp -r model/$$t $(OPENPDKS_INSTALL_DIR)/libs.tech/; done
	find $(OPENPDKS_INSTALL_DIR) -name __pycache__ -prune -exec rm -rf {} + || true
	touch $@

# Public 9-track libraries ICsprout55_9T{S,H,L}VT_basic (every cell has the well bias pins VNW / VPW)
install-std:
	@set -eu; \
	for vt in SVT HVT LVT; do \
		src="IP/STD_cell/ICsprout55_SC9T_BASIC_$$vt"; \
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
	src=IP/IO; dst="$(OPENPDKS_INSTALL_DIR)/libs.ref/IC055L_GPIO3P3V_CDG"; \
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
	rm -rf $(OPENPDKS_INSTALL_DIR)

.PHONY: open-unzip install-std install-generated install-vendor-io install-filldens
