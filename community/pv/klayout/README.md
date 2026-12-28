# Physical verification

The [DRC](drc/), [LVS](lvs/) and [script](scripts/) entry points keep the names used by ECC.
Use [preview/](preview/) for fast block checks. It contains separate DRC, density and antenna
decks and their rule index. Both flows use [the same LVS deck](lvs/ics55.lvs).

The [generator](tools/svrf2klayout.py) writes only to `preview/`. Run it with `--check` to
compare its output with the committed decks. The [standalone filler](scripts/filler_standalone.rb)
and [standalone seal ring script](scripts/sealring_standalone.py) remain available for comparison.

## ECC entry points

Thin wrappers with the file names and `-rd` options that ECC's post-harden KLayout checks expect
(`pv/klayout/drc/{ics55,ics55_density,ics55_ant}.drc`, `lvs/ics55.lvs`, `scripts/{filler.rb,sealring.py}`). They contain
no rules: each one sets a few defaults, maps the ECC options to the options of the decks in `tech/klayout/tech/`
(generated from the reference runsets) and runs the real deck.

| Wrapper | Runs | ECC option -> deck option |
|---|---|---|
| `drc/ics55.drc` | `tech/klayout/tech/ics55.drc` | `feol` / `beol` / `offgrid` = `false` -> `unselect` (rule groups below); `rules=A,B` -> `select`; the density rules (`*_D_<n>`) are left out, `ics55_density.drc` checks them; `thr` -> `threads`; defaults `flat=1`, `chip_level=auto` |
| `drc/ics55_density.drc` | the same deck, density rules only (`select _D_[0-9]`) | `window_step` (only 50, the reference window step); `thr`; defaults `flat=1`, `density_edge=check`, `chip_level=auto` |
| `drc/ics55_ant.drc` | `tech/klayout/tech/ics55_antenna.drc` | `thr`; default `flat=1` |
| `lvs/ics55.lvs` | `tech/klayout/tech/ics55.lvs` | `blackbox_cells=A,B` (names) -> a blank separated list of whole-name patterns; default `run_mode=deep` (compare cell by cell); `target_netlist` as is |
| `scripts/filler.rb` | `tech/klayout/tech/ics55_fill.py` | `input`, `output`, `topcell`, `threads` as is |
| `scripts/sealring.py` | `tech/klayout/tech/ics55_sealring.py` | `--input --output --die-width --die-height --top-cell`; the ring cell is renamed `ics55_sealring` (ECC's netlist ignores that name); default `--corner 30` (the script's 67.7 bend puts SRINGBLK over ECC's corner cells) |

Rule groups of `ics55.drc` (by rule name): `beol` = `SRCK*`, the metal / via / RDL / pad rules (`MET1*`, `M2..M8*`, `V1..V8*`,
`T4V2*`, `T4M2*`, `RV*`, `RDL*`, `COVER*`, `DEUPAD*`, `EFU*`, `CB*`, `SL*`, `MOM*`) and the metal dummy rules (`MnDUM*`,
`T4M2DUM*`); `feol` = every other rule; `offgrid` = a vertex-on-1-nm-grid check of every layer (`FLAG OFFGRID`),
implemented in the wrapper because the generated deck does not translate it.

Differences to know about:

* The black-box LVS of the deck (`blackbox_cells`) removes the devices inside the listed cells and compares them as one
  device with their pins; it is not KLayout's `blank_circuit`.
* The density wrapper checks the density windows over the seal ring (`density_edge=check`); the deck's own
  default skips them.
* `scripts/filler.rb` groups fill instances into `<LAYER>_DM_FILL` cells so ECC can count them.
* The wrappers need the decks next to them in this community tree (`tech/klayout/tech`) or in the installed PDK
  (`libs.tech/klayout/tech`).
