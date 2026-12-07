# iocell_gen: generated IO cell libraries

> **EXPERIMENTAL. Not silicon proven. Not ESD / latch-up qualified** (the clamps and drivers are
> ESD devices of the DRC deck and pass its ESD rules since 2026-12-07; robustness only estimated,
> `hacking/io_gen/ESD_ESTIMATES.md`). Power-on control since
> 2026-12-07 (SYMBI-91): with VDD off every output is Hi-Z, the supply order is free (residual:
> ~1.2 V pad pulse during an IOVDD ramp below ~1.2 V, `hacking/io_gen/NOTES.md`).

| Library | What | Cells |
|---|---|---|
| [`ics55io`](ics55io/README.md) | 3.3 V IO ring cells generated with [c4m-flexio](https://gitlab.com/Chips4Makers/c4m-flexio) (Chips4Makers, PDKMaster) for ICsprout 55 nm: input, output (4 / 16 / 30 mA names), tri-state, bidirectional, analog, the four supply pads, corner, fillers, bond pad | 23 |

`ics55io` is the only IO library of the PDK and the default (the vendor v2 IO `IC055L_GPIO3P3V_CDG` is
excluded: its GDS has no active / gate poly layers, so it cannot be checked by LVS). It is selected like a
standard cell library is selected with `--scl`:

```bash
librelane --pdk icsprout55 --pad ics55io --manual-pdk config.yaml   # or PAD_CELL_LIBRARY: ics55io
```

`demo_chip/` is a chip with these pads (Chip flow, 9-track core, `demo_counter` macro).

## Contents and how the views are made

```
iocell_gen/ics55io/          # laid out like icsprout55/libs.ref/ics55io/ (install.sh copies it)
  gds/ics55io.gds.gz         # all cells (gzipped here)
  lef/ics55io.lef            # sites ics55io_site / ics55io_corner_site, one MACRO per cell
  liberty/ics55io_<corner>.lib.gz   # NLDM, the 5 STA corners of the PDK config (pre-layout)
  verilog/ics55io.v          # functional models, supply pins under `ifdef USE_POWER_PINS
  verilog/ics55io_bb.v       # blackboxes
  cdl/ics55io.cdl            # LVS netlists (the ones the layouts are LVS clean against)
  spice/ics55io.spice        # ngspice netlists (libs.tech/ngspice models)
  doc/cells.json             # size, class, pins (layers, antenna areas) per cell
  cell_list, README.md
```

Everything is built from the generator by scripts in `hacking/io_gen` (third party code runs in
an isolated container; the patches to c4m-flexio are in `hacking/io_gen/patches/`):

```bash
cd hacking/io_gen
./run.sh fetch && ./run.sh build                       # once: pinned c4m-flexio / PDKMaster
./run.sh gen /work/out/lib $(cat views/cells.txt)      # generate (GDS + CDL per cell)
JOBS=3 ./regress.sh lib $(cat views/cells.txt)         # KLayout DRC / LVS / negative control
views/mkviews.sh out/lib ../../iocell_gen/ics55io      # views + liberty (~5 min)
```

`install.sh` copies the views into `icsprout55/libs.ref/ics55io`, unpacks GDS and liberty and
adds the netgen reference netlist (`spice/ics55io_lvs.spice`, `hacking/magic/lvs_netlist.py`).
The LibreLane configuration is `icsprout55/libs.tech/librelane/ics55io/config.tcl` (pad ring
settings) plus the `PAD_CELL_LIBRARY` branch of `libs.tech/librelane/config.tcl` (views, liberty,
deck switches `IO=1825` / `TGOX_25`).
