# ICS55 device models

The v1.1 model libraries and their dependencies are included in Git.
Keep each library next to its wrapper files and `mos/` directory. The
[model usage guide](ICsprout_v1p1_model_usage_guide.pptx) covers process
corners and statistical simulation.

## BSIM4

The model release notes dated 2026-03-24 identify BSIM4 parameter updates
for two 1.2 V high-threshold devices. Both libraries use the terminal order
**drain, gate, source, bulk**.

| Device | Subcircuit | Core in the `.lib` example | Core in the `include` example |
| --- | --- | --- | --- |
| NMOS | `nm1p2_hvt_lp` | `mos/nhvt.mdl` | `mos/nhvt_spe.mdl` |
| PMOS | `pm1p2_hvt_lp` | `mos/phvt.mdl` | `mos/phvt_spe.mdl` |

The core files are protected. Use a simulator that supports the selected
library's protection format. This distribution does not include plaintext
BSIM4 model cards or a ready-to-run ngspice library. The v1.1 number
identifies the model release. The BSIM4 revision is unspecified.

### Loading the models

Choose one of the following pre-layout netlist fragments. Run from the
directory containing the named library so its relative paths resolve.
Load the process corner first, then `pre_layout`. Omit `pre_layout` for
post-layout simulation. The wrappers load the protected cores.

This `.lib` example uses the typical corner for both transistors.

```spice
.lib 'ICsprout_55LLULP1225_V1p1_hsp.lib' tt_mos
.lib 'ICsprout_55LLULP1225_V1p1_hsp.lib' pre_layout
XN out in 0   0   nm1p2_hvt_lp w=1u l=0.1u nf=1 mr=1
XP out in vdd vdd pm1p2_hvt_lp w=1u l=0.1u nf=1 mr=1
```

For netlists using `include` with named sections, enable `+spice` for
pre-layout simulation as directed in the supplied model instructions.

```text
include "icsprout_55llulp1225_v1p1_spe.lib" section=tt_mos
include "icsprout_55llulp1225_v1p1_spe.lib" section=pre_layout
XN (out in 0   0)   nm1p2_hvt_lp w=1u l=0.1u nf=1 mr=1
XP (out in vdd vdd) pm1p2_hvt_lp w=1u l=0.1u nf=1 mr=1
```

Both fragments use `in`, `out` and `vdd` from the surrounding circuit.
For other fixed corners, replace `tt_mos` with `ff_mos`, `ss_mos`,
`fnsp_mos` or `snfp_mos`.
