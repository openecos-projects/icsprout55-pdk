# xschem for icsprout55

Schematic entry and ngspice simulation with the ICS55 devices, in the style of the IHP sg13g2
and sky130 xschem kits. The device symbols have the parameter names, defaults and pin order of
the layout generators (KLayout PCells `libs.tech/klayout/python/ics55_pycell_lib`, Magic
`libs.tech/magic/ics55.tcl`, see `hacking/magic/devices.md`), so an xschem netlist goes into
LVS against a layout built from those generators unchanged.

| path | content |
|---|---|
| `xschemrc` | library path, model paths, netlist directory, ngspice setup |
| `ics55_xschem.tcl` | Tcl helpers of the symbols (sourced by xschemrc) |
| `ics55_pr/` | device symbols (one per generator device) + `corner.sym` + `gallery.sch` |
| `ics55_tests/` | test benches (`run_tests.sh` netlists and simulates them in batch) |
| `../../libs.ref/<lib>/xschem/` | cell symbols of the standard cell / IO libraries (made by install.sh) |

All symbols are generated (`hacking/xschem/gen_xschem.py`, the test benches by
`hacking/xschem/gen_tests.py`); change the generators, not the files.

## Use

```bash
cd myproject
cp $PDK_ROOT/icsprout55/libs.tech/xschem/xschemrc .     # or: xschem --rcfile <that file>
xschem                                                   # GUI
xschem -n -s -q -x --no_x -o $PWD/simulations my.sch     # batch spice netlist
```

`PDK_ROOT` / `PDK` are taken from the environment; without them the xschemrc uses the PDK it
sits in. Symbols are referenced as `ics55_pr/<device>.sym` and
`<lib>/xschem/<cell>.sym` (e.g. `ICsprout55_9TSVT_basic/xschem/INVX1_9TSVT.sym`,
`ics55io/xschem/C4MIO_IOPadIn.sym`). Netlists and simulations go to `./simulations`; the
xschemrc writes a `.spiceinit` there with `set ngbehavior=hsa` (the ICS55 models are HSPICE
syntax: `.lib` sections, `.option scale=0.9`, parameter functions). Outside that directory run
`ngspice -D ngbehavior=hsa ...`.

The corner symbol, the diode `lvs_format` and the R / C labels run Tcl (`tcleval`): the xschem
GUI asks once per session (answer yes), or set `xschem_execute_scripts yes` in your xschemrc.

### Models: `ics55_pr/corner.sym`

Place one per test bench (`only_toplevel=true`). Attributes:

| attribute | values | netlist |
|---|---|---|
| `corner` | `tt` `ff` `ss` `fs` `sf` (`fnsp` / `snfp` / `mc` also) | `.lib <ngspice>/ICsprout_55LLULP1225_V1p1_hsp.lib <c>_mos` and `<c>_dio`, `_res`, `_mom`, `_var`, `_bjt` (the passive sections have tt / ff / ss only: tt for fs / sf) |
| `prelayout` | `0` / `1` | `1` selects `<corner>_mos_pre` (contact to poly edge capacitance of pre-layout simulation) |
| `libs` | `none` or comma separated libs.ref names | `.include libs.ref/<lib>/spice/<lib>.spice` per library (standard cell / IO subcircuits) |

## Device symbols (`ics55_pr`)

| devices | pins | parameters (default = minimum generator device) | ngspice (`format`) | LVS / CDL (`lvs_format`) |
|---|---|---|---|---|
| MOS `nm1p2_{svt,lvt,hvt}_lp`, `pm1p2_*`, `nnat1p2_lp`, `nm2p5_lp`, `pm2p5_lp`, `nnat2p5_lp`, `nmod3p3_lp`, `pmod3p3_lp`, `nnatod3p3_lp` | D G S B | `w` total width of all fingers, `l`, `nf`, `m` | `X.. d g s b <model> w= l= nf= mr=<m>` | `M.. D G S B <model> W= L= nf= m=` |
| diodes `dio_1p2_np_pw{,_lvt,_hvt}_lp`, `dio_1p2_pp_nw{,_lvt,_hvt}_lp`, `dio_2p5_np_pw_lp`, `dio_2p5_pp_nw_lp` | PLUS MINUS (anode, cathode) | `w`, `l` of the diode AA | `D.. a c <model> area='w*l' pj='2*(w+l)'` | `D.. AREA=<w*l> PJ=<2(w+l)>` |
| poly resistors `re_npo_2t`, `re_ppo_2t`, `re_npo_sab_2t`, `re_ppo_sab_2t`, `re_hrpo_2t`; diffusion `re_ndif_2t`, `re_pdif_2t`, `re_ndif_sab_2t`, `re_pdif_sab_2t`; N-well `re_nwsti_2t`; metal `re_m1_2t` .. `re_m5_2t`, `re_tm2_2t` | PLUS MINUS (= subckt n2 n1) | `w`, `l` | `X.. PLUS MINUS <model> w= l= mr=1` | `X.. PLUS MINUS <model> W= L=` |
| `mom_2t` | PLUS MINUS (= subckt a b) | `lf` finger length, `nf` fingers, `bm`, `tm` bottom / top metal | `X.. a b mom_2t lf= nf= bm= tm= mr=1` | `X.. mom_2t lf= nf= bm= tm=` |
| `ptap`, `ntap`, `pguard`, `nguard` | SUB / WELL | `w`, `l` | comment line only (no device) | comment line |

Values are SPICE numbers with units (`w=1u`), as in the sg13g2 symbols. The parameter names
are the generator ones (`magic::netlist_to_layout` / `ics55::*_convert` read them back); the
layout-only generator parameters (`gc`, `sdconn`, `guard`, `doports`, `mv`) have no symbol
parameter. Mapping details, derived from the models in `libs.tech/ngspice` and the generators:

- MOS: the model subcircuits take `w` as the total width (`wef = (w*0.9 + ..)/nf`), so `w` is
  the total width of one multiplier, as in the PCells (finger width = w / nf, >= wmin). `m`
  becomes the model's `mr` (passed to the BSIM4 instance as `m`, also used by its mismatch
  geometry); the PCells draw m multipliers as extra fingers in one ring, LVS sees W = w * m.
- `.option scale=0.9` is set by the model library: give drawn sizes, the models shrink them.
- The symbols check `l >= lmin` and `w / nf >= wmin` (xschem `drc` attribute, `ics55::mos_drc`).
- Diodes: `area` / `pj` in m^2 / m of the drawn AA, as the PCell / IO netlists write them.
  ngspice does not apply `.option scale` to the diode `area` / `pj` (checked with a test
  model); whether HSPICE shrinks them with the 0.9 scale is not known here (open question of
  the model port, up to 23 % in the diode current).
- Resistors: the label shows the nominal R = rsh (l ra 0.9 - 2 dl) / (w ra 0.9 - 2 dw) of the
  model (25 C, 0 V); MOM: C = cf / 2 of `mom/mom.ckt`.
- The MOS label `id=` is ngspice back annotation of the BSIM4 instance `m1` inside the model
  subcircuit (`@m.x<name>.m1[id]`, needs a `.save` of it).

Not in the kit (no generator, no symbol): varactors, BJTs, 3-terminal resistors, `re_nwaa_2t`,
`mom_3t`.

## Cell symbols (`libs.ref/<lib>/xschem`)

`install.sh` writes one symbol per cell of `ICsprout55_9T{S,H,L}VT_basic`, `ics55io`, `ics55t9`,
`ics55t7`: pin directions from the LEF, pin order from `spice/<lib>.spice` (the netlist the
symbols point at). Inverters / buffers and the 2-4 input AND / NAND / OR / NOR get gate shapes,
the other cells boxes (inputs left, outputs right; IO: `pad` right). Supply pins (LEF USE
POWER / GROUND) are not drawn: they are attributes with default nets, like the IHP cells —
standard cells `VDD=VDD VSS=VSS VNW=VDD VPW=VSS`, ics55io `vdd=VDD vss=VSS iovdd=IOVDD
iovss=IOVSS`; set them on an instance to use other nets. Include the library netlist with the
corner symbol (`libs=ICsprout55_9TSVT_basic`).

## Test benches (`ics55_tests`)

| bench | what | results |
|---|---|---|
| `tb_mos_iv.sch` | nm1p2_svt_lp / pm1p2_svt_lp Id-Vds families, w=1u l=0.06u | Idsat, Ioff per um |
| `tb_inv_stdcell.sch` | `INVX1_9TSVT`: transfer curve, FO4 transient | Vm, gain, tpHL, tpLH |
| `tb_diode.sch` | dio_1p2_np_pw_lp / dio_1p2_pp_nw_lp forward I-V | I at 0.6 V |
| `tb_res.sch` | six resistor types | R = V / I |
| `tb_mom_ac.sch` | mom_2t lf=10u nf=20 M1-M4, AC | C at 1 MHz |
| `tb_io_out.sch` | `C4MIO_IOPadOut4mA` into 5 pF | pad rise / fall delay |
| `inv_mos.sch` / `.sym`, `tb_inv_mos.sch` | inverter subcircuit of generator MOS devices (also the LVS loop schematic) | Vm, delays |

```bash
ics55_tests/run_tests.sh [workdir]     # all benches (tb_mos_iv, tb_inv_stdcell at tt ff ss fs sf)
```

Each bench prints `RESULT <name> <value>` lines and writes CSV curves; `run_tests.sh` checks the
results against sanity windows (corner ordering ss < tt < ff for the MOS and the delay).
tt results (2026-12-04): NMOS Idsat 552 uA/um, PMOS 297 uA/um; INVX1 Vm 0.58 V, FO4 tpHL /
tpLH 12.8 / 17.6 ps; re_npo_2t 1u x 10u 109 ohm, re_hrpo_2t 2u x 20u 9.80 kohm; mom_2t 81.1 fF;
4 mA IO pad 2.2 / 2.5 ns into 5 pF.

## Checks

- `hacking/xschem/check_symbols.py --out DIR`: every PCell / Magic device has a symbol with
  the same parameters, defaults and pins; the xschem `format` / `lvs_format` lines equal the
  PCell library's SPICE / CDL lines (several sizes per device); xschem netlist and reference
  netlist simulated side by side give identical currents; MOS drain current sign, gate
  current, m and nf scaling; diode direction and area scaling; R and C against the model
  formulas; cell symbol pin order against the `.subckt` lines.
- `hacking/xschem/lvs_loop.py --out DIR`: xschem LVS netlist of `inv_mos.sch` -> layout from
  the KLayout PCells -> KLayout LVS (match, and a negative test), KLayout DRC of that layout.

See `hacking/xschem/README.md` for the generators and the verification results.
