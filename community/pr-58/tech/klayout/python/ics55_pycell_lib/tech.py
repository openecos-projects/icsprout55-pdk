"""Technology tables of the ICS55 PCells: GDS layers, design rules, device tables.

The rule table R and the device tables are the ones of the Magic device generators
(libs.tech/magic/ics55.tcl, the `R` array and `mosdev` / `diodev` / `resdev` / `mresdev`);
the names and the Calibre rule each value comes from are documented there. Keep both in
sync: the regression (hacking/klayout_pcells/pcells_test.py) checks that the two generators
draw the same polygons.
"""

# GDS layer / datatype of every drawing layer used (vendor layer map, hacking/layermap and
# the layer definitions of the Calibre / KLayout decks).
LAYERS = {
    'ACT': (2, 1), 'ACTres': (2, 4), 'NW': (9, 1), 'NW1res': (9, 4),
    'NVT1': (17, 1), 'PVT1': (18, 1), 'NVT3': (21, 1), 'PVT3': (22, 1),
    'TGOX': (28, 1), 'POLY': (41, 1), 'POLYres': (41, 4),
    'NP': (52, 1), 'PP': (53, 1), 'HRP': (54, 1), 'SAB': (71, 1), 'CT': (72, 1),
    'MET1': (81, 1), 'MET1res': (81, 4), 'MET1pin': (81, 6),
    'MET2': (82, 1), 'MET2res': (82, 4), 'MET2pin': (82, 6),
    'MET3': (83, 1), 'MET3res': (83, 4), 'MET3pin': (83, 6),
    'MET4': (84, 1), 'MET4res': (84, 4), 'MET4pin': (84, 6),
    'MET5': (85, 1), 'MET5res': (85, 4), 'MET5pin': (85, 6),
    'T4M2': (103, 1), 'T4M2res': (103, 4), 'T4M2pin': (103, 6),
    'VIA1': (91, 1), 'VIA2': (92, 1), 'VIA3': (93, 1), 'VIA4': (94, 1), 'T4V2': (113, 1),
    'OD': (154, 12), 'DIODE': (191, 12), 'PSUB': (261, 12), 'HRPBLK': (385, 12),
    # used by the devices without a Magic generator (extra.py)
    'MET1mom': (81, 10), 'MET2mom': (82, 10), 'MET3mom': (83, 10), 'MET4mom': (84, 10),
    'MET5mom': (85, 10), 'MET1dmblk': (81, 3), 'MET2dmblk': (82, 3), 'MET3dmblk': (83, 3),
    'MET4dmblk': (84, 3), 'MET5dmblk': (85, 3), 'MOMLVS1': (323, 12), 'MOMTER': (282, 12),
    # used by the devices of extra2.py (3-terminal resistors, varactors, BJTs, wells, RDL)
    'DNW': (7, 1), 'DGOX': (27, 1), 'RDL': (123, 1), 'ALPADres': (122, 4),
    'BJT': (195, 12), 'VARAM': (193, 12), 'RESCKTLVS': (314, 12), 'RES3TPOLY': (329, 12),
    'RFTER': (243, 12), 'METBLK': (361, 12), 'RDLpin': (123, 6),
    # used by the devices of rf.py (spiral inductor)
    'RV': (120, 1), 'INDALL': (302, 12), 'DMYBLK': (359, 12),
}

# Metal name of the Magic generator -> (drawing layer, resistor marker, pin layer)
METALS = {
    'm1': ('MET1', 'MET1res', 'MET1pin'), 'm2': ('MET2', 'MET2res', 'MET2pin'),
    'm3': ('MET3', 'MET3res', 'MET3pin'), 'm4': ('MET4', 'MET4res', 'MET4pin'),
    'm5': ('MET5', 'MET5res', 'MET5pin'), 'm6': ('T4M2', 'T4M2res', 'T4M2pin'),
}

# Magic paint type (as used by ics55.tcl) -> GDS drawing layers it writes (the cifoutput
# section of ics55.tech). Painting is a union per layer, which is what Magic produces for
# the combinations the generators draw.
_DIFF = ['ndiff', 'pdiff', 'mvndiff', 'mvpdiff', 'nsd', 'psd', 'mvnsd', 'mvpsd',
         'ndiode', 'ndiodelvt', 'ndiodehvt', 'pdiode', 'pdiodelvt', 'pdiodehvt',
         'mvndiode', 'mvpdiode']
_FET = ['nfet', 'nfetlvt', 'nfethvt', 'nfetnat', 'pfet', 'pfetlvt', 'pfethvt', 'mvnfet',
        'mvnfetnat', 'mvpfet', 'mvnfetod', 'mvnfetodnat', 'mvpfetod']
_DIFFCONT = ['ndc', 'pdc', 'mvndc', 'mvpdc', 'nsc', 'psc', 'mvnsc', 'mvpsc', 'ndic',
             'ndiclvt', 'ndichvt', 'pdic', 'pdiclvt', 'pdichvt', 'mvndic', 'mvpdic']
TYPES = {}
for _t in _DIFF:
    TYPES[_t] = ['ACT']
for _t in _FET:
    TYPES[_t] = ['ACT', 'POLY']
for _t in _DIFFCONT:
    TYPES[_t] = ['ACT', 'CT', 'MET1']
TYPES.update({
    'poly': ['POLY'], 'pc': ['POLY', 'CT', 'MET1'],
    'rnpo': ['POLY'], 'rppo': ['POLY'], 'rnposab': ['POLY'], 'rpposab': ['POLY'],
    'rhrpo': ['POLY'],
    'm1': ['MET1'], 'm2': ['MET2'], 'm3': ['MET3'], 'm4': ['MET4'], 'm5': ['MET5'],
    'm6': ['T4M2'],
    'rm1': ['MET1', 'MET1res'], 'rm2': ['MET2', 'MET2res'], 'rm3': ['MET3', 'MET3res'],
    'rm4': ['MET4', 'MET4res'], 'rm5': ['MET5', 'MET5res'], 'rm6': ['T4M2', 'T4M2res'],
    'via1': ['VIA1', 'MET1', 'MET2'], 'via2': ['VIA2', 'MET2', 'MET3'],
    'via3': ['VIA3', 'MET3', 'MET4'], 'via4': ['VIA4', 'MET4', 'MET5'],
    'via5': ['T4V2', 'MET5', 'T4M2'],
    'nimp': ['NP'], 'pimp': ['PP'], 'nvt1': ['NVT1'], 'pvt1': ['PVT1'], 'nvt3': ['NVT3'],
    'pvt3': ['PVT3'], 'nwell': ['NW'], 'tgox': ['TGOX'], 'odmk': ['OD'],
    'psubmk': ['PSUB'], 'diodemk': ['DIODE'], 'sab': ['SAB'], 'polyres': ['POLYres'],
    'hrp': ['HRP'], 'hrpblk': ['HRPBLK'],
    # not Magic types: markers of the devices of extra.py
    'actres': ['ACTres'], 'nwres': ['NW1res'], 'momlvs1': ['MOMLVS1'], 'momter': ['MOMTER'],
    # markers and layers of extra2.py
    'dnwell': ['DNW'], 'dgox': ['DGOX'], 'rdl': ['RDL'], 'alpadres': ['ALPADres'],
    'bjtmk': ['BJT'], 'varam': ['VARAM'], 'resckt': ['RESCKTLVS'], 'res3t': ['RES3TPOLY'],
    'rfter': ['RFTER'], 'metblk': ['METBLK'],
    # rf.py: RDL and RV (Magic m7 / via6), inductor markers (not Magic types)
    'm7': ['RDL'], 'via6': ['RV', 'T4M2', 'RDL'], 'indall': ['INDALL'], 'dmyblk': ['DMYBLK'],
})
for _i in range(1, 6):
    TYPES['m%dmom' % _i] = ['MET%dmom' % _i]
    TYPES['m%ddmblk' % _i] = ['MET%ddmblk' % _i]
# pin (port) layer per Magic metal type
PINLAYER = {'rdl': 'RDL', 'm7': 'RDL', 'm1': 'MET1', 'm2': 'MET2', 'm3': 'MET3', 'm4': 'MET4', 'm5': 'MET5', 'm6': 'T4M2'}

# Design rules (um): the R array of ics55.tcl, same names and values.
R = {
    'grid': 0.005, 'ct': 0.09, 'ct_s': 0.11, 'ct_s_arr': 0.14, 'ct_aa_enc': 0.015,
    'ct_aa_enc2': 0.03, 'ct_po_enc': 0.01, 'ct_po_enc2': 0.04, 'ct_po_aa_s': 0.065,
    'ct_gate_s': 0.055, 'ct_gate_s_mv': 0.09, 'ct_m1_enc2': 0.04, 'ct_m1_enc': 0.03,
    'm1_w': 0.09, 'm1_s': 0.09, 'm1_eol_s': 0.12, 'm1_a': 0.042, 'm2_w': 0.10, 'm2_a': 0.052,
    'v_w': 0.09, 'v_m1_enc2': 0.04, 'v_m2_enc': 0.005, 'v_m2_enc2': 0.02,
    'po_w': 0.06, 'po_s': 0.12, 'po_ext': 0.14, 'po_ext_nat': 0.32, 'po_aa_s': 0.05,
    'po_head_gap': 0.10, 'aa_s': 0.11, 'aa_s_tg': 0.16, 'imp_aa_enc': 0.12,
    'imp_gate_sd': 0.30, 'imp_gate_po': 0.16, 'imp_po_enc': 0.15, 'imp_tap_enc': 0.02,
    'imp_tap_s': 0.02, 'nw_aa_enc': 0.15, 'nw_aa_enc_tg': 0.31, 'nw_w': 0.47,
    'tg_aa_enc': 0.25, 'tg_gate_sd': 0.32, 'psub_aa_enc': 0.285, 'psub_ring_s': 0.10,
    'tap_w': 0.15, 'tg_psub_ext': 0.47, 'm1_s_wide': 0.50, 'ring_m1_s': 0.15,
    'dio_mk_enc': 0.10, 'sab_ct_s': 0.21, 'sab_po_ext': 0.21, 'pores_ext': 0.20,
    'res_imp_enc': 0.18, 'hrp_enc': 0.20, 'hrp_sab_ext': 0.22, 'hrp_pp_ovl': 0.30,
}

# MOS devices: polarity, gate type, Vt implant, oxide, native, OD, min l / w per finger
MOSDEV = {
    'nm1p2_svt_lp': dict(pol='n', gate='nfet', vt=[], ox='core', nat=0, od=0, lmin=0.06, wmin=0.12),
    'nm1p2_lvt_lp': dict(pol='n', gate='nfetlvt', vt=['nvt1'], ox='core', nat=0, od=0, lmin=0.06, wmin=0.12),
    'nm1p2_hvt_lp': dict(pol='n', gate='nfethvt', vt=['nvt3'], ox='core', nat=0, od=0, lmin=0.06, wmin=0.12),
    'pm1p2_svt_lp': dict(pol='p', gate='pfet', vt=[], ox='core', nat=0, od=0, lmin=0.06, wmin=0.12),
    'pm1p2_lvt_lp': dict(pol='p', gate='pfetlvt', vt=['pvt1'], ox='core', nat=0, od=0, lmin=0.06, wmin=0.12),
    'pm1p2_hvt_lp': dict(pol='p', gate='pfethvt', vt=['pvt3'], ox='core', nat=0, od=0, lmin=0.06, wmin=0.12),
    'nnat1p2_lp': dict(pol='n', gate='nfetnat', vt=[], ox='core', nat=1, od=0, lmin=0.70, wmin=0.50),
    'nm2p5_lp': dict(pol='n', gate='mvnfet', vt=[], ox='mv', nat=0, od=0, lmin=0.28, wmin=0.21),
    'pm2p5_lp': dict(pol='p', gate='mvpfet', vt=[], ox='mv', nat=0, od=0, lmin=0.28, wmin=0.21),
    'nnat2p5_lp': dict(pol='n', gate='mvnfetnat', vt=[], ox='mv', nat=1, od=0, lmin=2.00, wmin=0.50),
    'nmod3p3_lp': dict(pol='n', gate='mvnfetod', vt=[], ox='mv', nat=0, od=1, lmin=0.50, wmin=0.21),
    'pmod3p3_lp': dict(pol='p', gate='mvpfetod', vt=[], ox='mv', nat=0, od=1, lmin=0.40, wmin=0.21),
    'nnatod3p3_lp': dict(pol='n', gate='mvnfetodnat', vt=[], ox='mv', nat=1, od=1, lmin=2.00, wmin=0.50),
}

# junction diodes: polarity, Magic diode type, Vt implant, oxide
DIODEV = {
    'dio_1p2_np_pw_lp': dict(pol='n', type='ndiode', vt=[], ox='core'),
    'dio_1p2_np_pw_lvt_lp': dict(pol='n', type='ndiodelvt', vt=['nvt1'], ox='core'),
    'dio_1p2_np_pw_hvt_lp': dict(pol='n', type='ndiodehvt', vt=['nvt3'], ox='core'),
    'dio_1p2_pp_nw_lp': dict(pol='p', type='pdiode', vt=[], ox='core'),
    'dio_1p2_pp_nw_lvt_lp': dict(pol='p', type='pdiodelvt', vt=['pvt1'], ox='core'),
    'dio_1p2_pp_nw_hvt_lp': dict(pol='p', type='pdiodehvt', vt=['pvt3'], ox='core'),
    'dio_2p5_np_pw_lp': dict(pol='n', type='mvndiode', vt=[], ox='mv'),
    'dio_2p5_pp_nw_lp': dict(pol='p', type='mvpdiode', vt=[], ox='mv'),
}

# poly resistors: body type, implant, salicide block, high-R; min w / l
RESDEV = {
    're_npo_2t': dict(type='rnpo', imp='nimp', sab=0, hrp=0, wmin=0.40, lmin=0.40),
    're_ppo_2t': dict(type='rppo', imp='pimp', sab=0, hrp=0, wmin=0.40, lmin=0.40),
    're_npo_sab_2t': dict(type='rnposab', imp='nimp', sab=1, hrp=0, wmin=0.40, lmin=0.42),
    're_ppo_sab_2t': dict(type='rpposab', imp='pimp', sab=1, hrp=0, wmin=0.40, lmin=0.42),
    're_hrpo_2t': dict(type='rhrpo', imp='pimp', sab=1, hrp=1, wmin=2.00, lmin=1.40),
}

# metal resistors (MET AND METres): body type, metal, min width, min area
MRESDEV = {
    're_m1_2t': dict(type='rm1', met='m1', wmin=0.09, amin=0.042),
    're_m2_2t': dict(type='rm2', met='m2', wmin=0.10, amin=0.052),
    're_m3_2t': dict(type='rm3', met='m3', wmin=0.10, amin=0.052),
    're_m4_2t': dict(type='rm4', met='m4', wmin=0.10, amin=0.052),
    're_m5_2t': dict(type='rm5', met='m5', wmin=0.10, amin=0.052),
    're_tm2_2t': dict(type='rm6', met='m6', wmin=0.40, amin=0.40),
}

TAPDEV = ['ptap', 'ntap', 'pguard', 'nguard']
