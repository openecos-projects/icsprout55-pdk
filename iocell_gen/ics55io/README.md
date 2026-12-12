# ics55io: generated 3.3 V IO cells for ICsprout 55 nm

> **EXPERIMENTAL. Not silicon proven. Not ESD / latch-up qualified.** Since 2026-12-07 every
> clamp and driver array is an ESD device of the DRC deck (ESDIOE, SAB drain ballast, ESD1 on the
> NMOS drains; 1064 um rail clamp, 180 um N / 310 um P on every output, analog and input pad) and the
> ESD rules `ESDN_*` / `ESDP_*` / `ESD_*` pass in KLayout and Calibre. No TLP / HBM data exist:
> `hacking/io_gen/ESD_ESTIMATES.md` estimates ~2 kV HBM from the netlists under stated
> assumptions (IOPadIn too since its gate-off arrays, patch 0017). Diode sizes are partly guesses.
> **Power-on control (since 2026-12-07, SYMBI-91):** a VDD detector on IOVDD in every output pad
> holds the driver Hi-Z while VDD is below 0.45 .. 0.86 V (corners), so the supplies may come up
> and go down in any order. With VDD off I(IOVDD) is < 2.4 nA per output cell from every latch
> state (before: up to 52 mA in the 30mA cells); with VDD on the detector draws 0.31 .. 1.35 uA
> from IOVDD per output cell and the output delay grows by up to 0.07 ns. Residual: during an
> IOVDD ramp below ~1.2 V, with VDD off, an output can drive its pad up to ~1.2 V for ~0.1 us
> (1 us ramp); bring VDD up first if the board cannot accept that. Details:
> `hacking/io_gen/NOTES.md` "Power-on control", `hacking/io_gen/sim_results_v5.md`.

Generated with c4m-flexio (Chips4Makers / PDKMaster) and the patches and technology of
`hacking/io_gen` (README / NOTES there: decisions, guesses, verification). IO devices: the ICS55
v2 3.3 V devices with the OD marker (`nmod3p3_lp` / `pmod3p3_lp`, L 0.5 um); core devices
`nm1p2_svt_lp` / `pm1p2_svt_lp`. Select the library with `librelane --pad ics55io`.

## Cells

All IO cells are 80 x 180 um (pad side at y = 0, core side at y = 180), site `ics55io_site`
(1 x 180 um). Supplies of every cell (ring tracks, connected by abutment): `vss` / `vdd` (core,
1.2 V) and `iovss` / `iovdd` (IO, 3.3 V); the core pins are on MET2 / MET3 at the core edge.

| cell | pins | function | measured drive (ngspice, tt 25 C: IOL at 0.4 V / IOH at 2.4 V; ss 125 C 1.08 / 2.97 V) |
|---|---|---|---|
| `C4MIO_IOPadIn` | pad, p2c | p2c = pad | input: switching point 1.41 .. 1.75 V over corners (no hysteresis) |
| `C4MIO_IOPadOut4mA` | c2p, pad | pad = c2p | 6.2 / 4.6 mA; ss 3.9 / 2.0 mA |
| `C4MIO_IOPadOut16mA` | c2p, pad | pad = c2p | 18.5 / 18.5 mA; ss 11.8 / 8.1 mA |
| `C4MIO_IOPadOut30mA` | c2p, pad | pad = c2p | 30.8 / 32.3 mA; ss 19.7 / 14.2 mA |
| `C4MIO_IOPadTriOut4mA` / `16mA` / `30mA` | c2p, c2p_en, pad | pad = c2p_en ? c2p : Z | as the Out cells |
| `C4MIO_IOPadInOut4mA` / `16mA` / `30mA` | c2p, c2p_en, pad, p2c | as TriOut, p2c = pad | as the Out cells; input as IOPadIn |
| `C4MIO_IOPadAnalog` | pad, padres | pad to core through the secondary protection (padres) | - |
| `C4MIO_IOPadVdd` / `IOPadVss` | vdd / vss on the pad | core supply pads | core edge stubs (vdd MET3, vss MET4 / MET5) for the core ring |
| `C4MIO_IOPadIOVdd` / `IOPadIOVss` | iovdd / iovss on the pad | IO supply pads | - |
| `C4MIO_Corner` | supplies | corner, 180 x 180 um, site `ics55io_corner_site` | - |
| `C4MIO_Filler200` .. `Filler10000` | supplies | 1, 2, 5, 10, 20, 50 um spacers | - |
| `C4MIO_Bondpad` | pad (T4M2) | bond pad: 60 x 60 um CB opening on T4M2, ALPAD; 63 x 63 um | - |

Drive (since the ESD arrays of 2026-12-07; driven fingers N / P 1 / 1, 3 / 4, 5 / 7 of 30 / 31 um): the names now match IOL / IOH at tt; before, the NMOS side delivered about half of the name.
Vendor 3.3 V IO for comparison: IOL 3.15 .. 28.5 mA, IOH 4.8 .. 43 mA typ. over 8 strengths.
Full tables (all corners, transients, leakage, thresholds, input currents, sequencing, power-on
control): `hacking/io_gen/sim_results_v5.md` (v3: before the ESD arrays).

Input stage: an IOVDD powered inverter pair in front of the level down shifter (patch 0014), so
the switching point follows IOVDD (VT / IOVDD = 0.47 .. 0.48): 1.41 V at ss / IOVDD 2.97 V,
1.57 V at tt, 1.75 V at ff / IOVDD 3.63 V; the vendor values VIL 0.8 / VIH 2.0 V are met in every
corner. Static IOVDD current while the pad sits between the levels: tt 7 uA at 0.8 V, 42 uA at
2.0 V (worst 16 / 116 uA, ff), pA at 0 V and IOVDD. No pull resistors: do not leave input pads
floating.

## Analog pad (IOPadAnalog)

`pad` is the bond pad node (clamps and diodes on it); `padres` is the same signal behind the series
resistor and secondary protection. ngspice, netlist without layout parasitics, tt at 25 and 125 C:
DC transfer 0 .. 3.3 V both ways within 0.03 mV into a high impedance, about 750 - 760 ohm from `pad` to
`padres`, pad leakage below 5 nA; -3 dB: about 190 MHz pad -> padres (50 ohm source, 1 pF load),
about 19 MHz padres -> pad (10 pF load).

## Bond pads, fill, seal ring

The bond pad is a separate cell outside the IO cell (towards the die edge): its T4M2 overlaps the
3 um pad pin at the pad edge of the cell. LibreLane places it with `place_bondpad` (offset 8.5,
-61.5 from the cell origin) and makes the chip terminal on it; the pad ring therefore starts 85 um
from the die edge (`PAD_EDGE_SPACING`: 61.5 um bond pad + 10 um seal ring + 10 um isolation +
margin). Since 2026-12-08 the cells carry dummy poly of their own (PODUM 41;2 in the free area,
also in the gaps of the substrate / n-well tap strips under the tracks, which are now ~3.7 um strips
with 4.2 um gaps instead of solid: AA / M1 at most ~49 % in a 100 um band, was 81 % in IOPadVss /
IOPadIOVss; `hacking/io_gen/README.md` Step 8). The MOS capacitor of the RC trigger in IOPadIOVdd /
IOPadVdd is about half its former area (~3.35 pF, resistor 276 kohm, same time constant; the 1064 um
rail clamp is unchanged; Step 9), for the AA gradient (ACT_D_3) next to the supply pads. The chip level fill (`KLAYOUT_FILLER_SCRIPT`,
`ics55_fill.py`) adds the rest, and the seal ring (`ics55_sealring.py`) is drawn on the die edge as for
the vendor IO.

## Views

| view | file | notes |
|---|---|---|
| GDS | `gds/ics55io.gds` | Corner and Bondpad with the lower left corner at the origin |
| LEF | `lef/ics55io.lef` | pins from the GDS pin shapes; OBS = all other MET1 .. MET5 / T4M2 metal, cuts within 10 um of the core edge; antenna gate / diffusion areas of the signal pins from a net extraction of the layout |
| liberty | `liberty/ics55io_{tt_025C_1v20,ss_125C_1v08,ss_n40C_1v08,ff_n40C_1v32,ff_125C_1v32}.lib` | NLDM from ngspice (`hacking/io_gen/sim/char.py`), **pre-layout**: schematic netlist, no extracted parasitics, the bond pad as a 0.52 pF estimate at the pad pin; delay / transition (20-80 %) vs input slew and load (core to pad: 2 .. 50 pF; pad to core: 0.1 .. 10 ns pad slew, 2 .. 100 fF), tri-state enable / disable arcs, pin capacitances. No power or leakage data |
| Verilog | `verilog/ics55io.v`, `ics55io_bb.v` | functional / blackbox, supply pins under `USE_POWER_PINS` |
| CDL | `cdl/ics55io.cdl` | the netlists the layouts are LVS clean against (`re_ppo_sab_2t` is an empty stub: a device of the LVS deck) |
| SPICE | `spice/ics55io.spice` | ngspice (libs.tech/ngspice); `ics55io_lvs.spice` (netgen) is made by install.sh |

Deck switches for these cells: KLayout / Calibre DRC `IO=1825`, LVS `IO=TGOX_25` (the PDK config
sets them with `--pad ics55io`; the deck defaults 1833 / TGOX_33 are the former TG devices).

## Chip level (demo_chip, 2026-11-28)

`demo_chip/`: demo_chip's core (9-track ICsprout55_9TSVT_basic, two `demo_counter`
macros) with 32 ics55io pads (10 + 2 IOPadIn, 8 IOPadOut16mA, 8 IOPadInOut4mA, one of each
supply pad), 1.6 x 1.6 mm, LibreLane 3.0 Chip flow, run tag `ics55io`:
- Pad ring, bond pads (`place_bondpad`, one T4M2 terminal per bond pad, supplies included),
  corner, fillers: placed; `PAD_SPACING_MULTIPLE 2` is needed with the 1 um site.
- PDN: the core ring connects to the core supply stubs of IOPadVdd / IOPadVss
  (`-connect_to_pads`); PSM: all shapes of VDD and VSS connected, 0 power grid violations, IR drop
  report passes.
- Routing: 0 DRC after detailed routing; OpenROAD antenna 0.
- STA with the pad liberty (9 corners, pads in the paths: pad -> p2c ~0.7 ns, c2p -> pad ~2.3 ns at
  ss 125 C): setup WS 12.1 ns, hold WS 0.10 ns, no violations (20 ns clock). The demo sets
  `OUTPUT_CAP_LOAD 10000` (10 pF); the run reported here used LibreLane's default 33.5 fF, below
  the liberty table (extrapolated).
- LVS at transistor level of the routed chip (KLayout stream-out before seal ring and fill, against
  OpenROAD `write_cdl` + the std cell / pad / macro CDLs): **KLayout LVS (TGOX_25, deep) match**,
  4850 nets, 2748 + 2748 core, 178 + 174 OD, 134 diodes, 22 resistors extracted on both sides;
  negative control (c2p / c2p_en of one IOPadInOut4mA swapped in the schematic): no match.
  **Calibre LVS (TGOX_25) CORRECT** on the same layout and netlist. Not compared: the final GDS with
  seal ring and fill (fill carries no devices), Netgen (see the flow).
- DRC of the routed chip before fill (KLayout flat `IO=1825` and Calibre, same GDS): identical
  rule counts (except one M2_D_3 gradient window, 1 vs 2): density windows and `M2_W_3` (32580,
  minimum M2 width next to an empty area > 2 mm2; the rule counts M2 dummy fill as metal, so it
  is a pre-fill finding), no other rule.

- Seal ring + fill (KLayout.SealRing / KLayout.Filler, the PDK config passes `exclude_cells ^C4MIO_`
  to `ics55_fill.py`, so the pad cells only get T4M2 fill), Calibre DRC of the filled chip
  (IO=1825): density windows only (ACT_D_1_min 5, ACT_D_1_max 3, MET1_D_1_max 3, M2_D_1_min 2,
  PO_D_1/2_min 1, gradients *_D_3); M2_W_3 is gone. Without the exclusion the fill went into the
  pads: M3 / M4 / M5_D_1_max and 45 M1DUM_S_8.
- **Full run from the start** (run tag `full`, `OUTPUT_CAP_LOAD 10000`, about 9 min, 3.1 GB peak in a
  40 GB container, KLayout DRC / density / antenna skipped):
  route DRC 0, OpenROAD antenna 0, power grid 0; Netgen LVS (cells and pads as abstracts) match;
  STA 9 corners setup WS 11.2 ns, hold WS 0.104 ns; **1 max capacitance violation**, `clk_pad/p2c`
  111 fF over the 100 fF liberty limit (open); Magic DRC 255 markers, MET2 slivers 10 nm wide that
  Calibre does not find in the GDS. On the filled GDS with seal ring: **Calibre DRC density rules
  only** (13 rules; the chip does not meet density), **Calibre antenna 0** (28 checks; the same setup
  finds the 64 markers of the unrepaired demo_antenna that KLayout finds), **Calibre LVS
  (TGOX_25) CORRECT** at transistor level, INCORRECT with two signals of one pad swapped.
- **Not done on the full chip with open tools:** KLayout DRC (stopped), KLayout antenna (not finished
  in 4 h; 4 x 2 pad ring: 0 markers, 51 min). KLayout LVS was run on the former layout only.

The KLayout density step of the first chip run took about 4 h because its rule filter was lost in
the PDK config (fixed; it ran all 713 rules). Its run time and memory with the filter are not measured.

**Memory:** KLayout DRC of the filled chip runs flat. With 4 jobs it took about 54 GB (2026-11-28). The
PDK now uses 2 jobs, and since 2026-11-29 the decks release derived layers after their last use and two
quadratic copies are fixed (2.4 - 2.9 x less memory on the 4000 cell designs and the PLL). **Neither is
measured on this chip.** Run big jobs one at a time, in a container with a memory limit.

## Verification

See `hacking/io_gen/README.md` (Step 4) for the run: per cell KLayout DRC (density windows only)
and Calibre with the same counts, KLayout LVS match with device check and negative control,
antenna, a pad row / pad ring, and `demo_chip` (chip level).
