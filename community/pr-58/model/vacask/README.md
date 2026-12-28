# ICsprout55 models for VACASK

GENERATED from `../ngspice` (the ngspice copy of the vendor HSPICE models) by
`hacking/vacask/ngspice2vacask.py`: do not edit. Translation notes, the ngspice / VACASK
comparison and its results are in `hacking/vacask/README.md` of the openpdk repository.
Experimental, like the ngspice library: compared against ngspice, not against the vendor's
HSPICE / Spectre results or silicon.

## Use

```text
inverter
include "<PDK_ROOT>/<PDK>/libs.tech/vacask/ICsprout_55LLULP1225_V1p1_hsp.lib" section=tt_mos
model vsource vsource
vdd (vdd 0) vsource dc=1.2
vin (in 0) vsource dc=0.6
xn (out in 0 0) nm1p2_svt_lp w=1u l=0.06u
xp (out in vdd vdd) pm1p2_svt_lp w=2u l=0.06u
control
  options temp=27
  analysis op1 op
endc
```

The sections are those of the ngspice library; each loads the modules it needs: VACASK's
own `spice/*.osdi` and, for the MOS, `osdi/bsim4v5.va` of this directory (see BSIM4 below):

| devices | sections |
|---------|----------|
| MOS | `tt_mos` `ff_mos` `ss_mos` `fnsp_mos` `snfp_mos` `mc_mos`; pre-layout: `tt_mos_pre` ... `mc_mos_pre` |
| BJT | `tt_bjt` `ff_bjt` `ss_bjt` `mc_bjt` |
| diodes | `tt_dio` `ff_dio` `ss_dio` `mc_dio` |
| resistors | `tt_res` `ff_res` `ss_res` `mc_res` (3-terminal resistors also need a `*_dio` section) |
| varactors | `tt_var` `ff_var` `ss_var` `mc_var` |
| MOM capacitors | `tt_mom` `ff_mom` `ss_mom` `mc_mom` |

Device names, pins and parameters are those of the ngspice library and the xschem symbols
(`libs.tech/xschem/ics55_pr`): MOS, BJTs, resistors, varactors and MOM capacitors are
subcircuits, diodes model cards (`d1 (a c) dio_1p2_np_pw_lp area=1e-12 pj=4e-6`). The instance
multiplier is VACASK's `$mfactor=N` (ngspice `m=N`); the vendor's `mr` works as in ngspice.
Lengths are drawn sizes in metres, as in ngspice.

## Notes

* **`options scale=0.9`**: needed only for diodes given by `w` / `l` or at their model's
  default size (ngspice applies the library's `.option scale=0.9` to every device; in VACASK
  options belong to the deck). Diodes given by `area` / `pj` (the xschem symbols) and all other
  devices (MOS, BJT, resistor, varactor, MOM) give the same result with and without it.
* **Pre-layout**: the `<corner>_mos_pre` sections set `prelayout=1` (the contact to poly edge
  capacitance of pre-layout simulation) for every MOS; an instance `prelayout=0` / `1`
  overrides it. ngspice also takes `<corner>_mos` followed by `pre_layout` (the vendor usage,
  a global parameter); VACASK has no global parameters, so `pre_layout` stops the elaboration
  with a missing master `ics55_error_vacask_has_no_pre_layout_use_section_corner_mos_pre`.
* **Instance parameters**: VACASK stops on a parameter the subcircuit does not have (e.g.
  `sca` on a native MOS, which has no well); ngspice-47 ignores it without a message.
* **Model range**: a MOS geometry outside the vendor's binned cards stops the elaboration with
  a missing master `ics55_error_<device>_l_w_outside_the_model_cards` (ngspice refuses it too).
* **BSIM4**: the cards are BSIM4.5 (`version=4.5`), VACASK ships BSIM4.8.3 only. The MOS run
  on `sp_bsim4v5` (`osdi/bsim4v5.va`): ngspice's BSIM4v5 code converted to Verilog-A with
  VADistiller, the model ngspice and HSPICE use for these cards. VACASK compiles it with
  OpenVAF (`openvaf-r`, which it needs for the behavioral sources of this library anyway) into
  `bsim4v5.osdi` in the working directory, ~3 s, once per directory (again when the `.va` is
  newer). Against ngspice-47 the MOS results agree to the solver tolerance (Id ~1e-5), with
  two exceptions where this model is the right one: ngspice-47 drops the stress (`sa sb sd`)
  and well proximity (`sca scb scc`) factors of the low field mobility (a bug of its BSIM4
  codes, fixed for ngspice-48; the Berkeley code keeps them, as this model does), so with these parameters set,
  e.g. from a layout extraction, ngspice-47's Id is off by up to 6 % (sa / sb) or more (well
  proximity: 13 - 19 % on `nmod3p3_lp` with sca = 20); and its hand-coded small-signal
  conductances differ from the derivative of its own currents by up to ~6e-5 (VACASK
  differentiates exactly).
  `hacking/vacask/ngspice2vacask.py --bsim4 v8` writes a library on VACASK's own `sp_bsim4v8`
  instead (no Verilog-A compile; core devices differ from BSIM4.5 by ~2e-4 in Id and 1-3 % in
  gate tunneling current, and `sp_bsim4v8` loses the drain conductance at exactly Vds = 0 and
  the junction capacitance at exactly zero bias in ac; details in the hacking README).
* **Licence**: `osdi/bsim4v5.va` is VADistiller output and carries its licence,
  AGPL-3.0-or-later (as VACASK's own device models; text in `osdi/AGPL-3.0-or-later.txt`);
  the BSIM4v5 code it comes from is Copyright (c) 2005 The Regents of the University of
  California, under the BSIM terms in `osdi/B4TERMS_OF_USE`. The rest of the library is
  under the PDK's licence.
* **Monte Carlo**: include the `mc_*` section and run the analyses in a VACASK `mc` loop
  (`mc name samples=N seed=S` ... `endmc`). Process variation is drawn once per sample,
  mismatch once per device. Mismatch is switched per instance: MOS `mismod=1`, resistors
  `resmis_mod=1`, varactors `mismod_var=1`, MOM `mismod_mom=1`, BJTs `mismod_bjt=1` (all
  default 0); the section-level switches of the same names have no effect, as in ngspice.
  Outside an `mc` loop the random functions return their nominal value. Every device family
  has its own process variables (1.2 V / 2.5 V BJTs, varactors, MOM: independent). VACASK
  0.3.4 samples Latin hypercube by default (`lh=1`) with an off-by-one: samples 1 and 2 share
  a bin and the last bin is unused (invisible at 1000 samples; `lh=0` draws independently).
* **Noise**: the resistors are voltage dependent: they carry ngspice's thermal noise of a
  `noisy=1` resistor, 4kT/R(v) at the operating point. Every varactor / MOM capacitor has
  ngspice's 1e15 ohm in parallel (a DC path for nodes between capacitors), with its noise.
* **Fixes of the ngspice copy** (2026-12-15, inherited here; `../ngspice/readme.txt`):
  `var1p2_npd_nw_lp` works in `mc_var`, the 2.5 V BJTs vary with their own process variables,
  `vnpn2p5_2x_lp` has a positive saturation current in ss, MOM and varactor process variables
  are separate, `mismod_bjt` defaults to 0, the resistors are noisy, `prelayout` works, and
  `nnat1p2_lp` keeps vsat(T) >= half its 25 C value (it failed above 113 C at w ~ 1 um), and
  the stress (LOD) threshold factor of `nnat1p2_lp` and `pm2p5_lp` is floored at 0.2 (the
  vendor card reaches 0 at w ~ 1 um / l ~ 1 um and at w ~ 3.3 um per finger: with sa / sb
  from a layout the threshold moved by volts).
