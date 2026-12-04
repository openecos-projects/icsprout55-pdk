"""ICS55 devices without a Magic generator (Magic has no extraction for them).

  re_ndif_2t, re_pdif_2t          silicided N+ / P+ diffusion resistor (ACTres marker)
  re_ndif_sab_2t, re_pdif_sab_2t  unsilicided diffusion resistor (SAB over the body)
  re_nwsti_2t                     N-well resistor under STI (NW1res marker)
  mom_2t                          MOM capacitor, interdigitated fingers on metals bm..tm

The geometry follows the device recognition of the Calibre LVS runset (the seeds rndif_2T,
rndifsab_2T_seed, rnwsti_2T, momcapXY of ICsprout_CalLVS_expanded.svrf, translated into
ics55.lvs) and the AAres_* / NWresSTI_* / MOM_* / SAB_* rules of the Calibre DRC deck; the
values are given with the rule names below. Same conventions as draw.py (um, 5 nm grid).
"""

import math

from .draw import Painter, R, up, dn, grow, bb_union, snapbox, minarea, ring, ncuts, _r3

DRESDEV = {
    're_ndif_2t': dict(pol='n', sab=0, wmin=0.40, lmin=0.40),
    're_pdif_2t': dict(pol='p', sab=0, wmin=0.40, lmin=0.40),
    're_ndif_sab_2t': dict(pol='n', sab=1, wmin=0.40, lmin=0.42),
    're_pdif_sab_2t': dict(pol='p', sab=1, wmin=0.40, lmin=0.42),
}
NWRESDEV = {'re_nwsti_2t': dict(wmin=1.8, lmin=1.0)}
MOMDEV = {'mom_2t': dict()}

# rules (um)
X = {
    'aares_imp_enc': 0.18,   # AAres_EN_1   NP / PP over the resistor AA
    'aares_ext': 0.20,       # AAres_EX_1   ACTres past the unsilicided resistor AA
    'sab_aa_ext': 0.21,      # SAB_EX_2     SAB past AA
    'sab_ct': 0.21,          # AAres_S_2 / SAB_S_6  SAB to CT, exactly 0.21
    'sab_aa_s': 0.21,        # SAB_S_3      SAB to (other) AA
    'nwr_ct_enc': 0.28,      # NWresSTI_EN_1  AA around the contacts, exactly 0.28
    'nwr_np_enc': 0.38,      # NWresSTI_EN_2  NP over the terminal AA
    'nwr_mk_ext': 0.20,      # NWresSTI_EX_1  NW1res past NW
    'nwr_aa_s': 0.50,        # NWresSTI_S_1   NW resistor to other AA
    'mom_fw': 0.10,          # finger width (the LVS property LF assumes 0.1)
    'mom_fs': 0.10,          # finger space (M2_S_1 0.10)
    'mom_end': 0.10,         # finger end to the opposite bus (Mn_S_1; Mn_S_5 waived in MOMTER)
    'mom_bus': 0.14,         # bus width
    'mom_via_x': 0.025,      # via in the bus, enclosure across (Vn_EN, 0 / 0.04 rule pairs)
    'mom_via_y': 0.07,       # via enclosure at the bus ends
}


# ---------------------------------------------------------------------------------------
# diffusion resistors
# ---------------------------------------------------------------------------------------

def dres_defaults(dev):
    # P+ resistors: the N+ ring biases their N-well (NW1_R_1), so on by default
    return dict(w=1.0, l=5.0, guard=1 if DRESDEV[dev]['pol'] == 'p' else 0, doports=0)


def dres_check(dev, p, log=None):
    d = DRESDEV[dev]
    p = dict(p)
    w = up(max(float(p['w']), d['wmin']))
    l = up(max(float(p['l']), d['lmin']))
    if d['sab']:
        sw = w + 2 * X['sab_aa_ext']  # SAB_A_1: SAB area >= 0.8
        if sw * l < 0.8:
            l = up(0.8 / sw)
    p.update(w=w, l=l)
    return p


def dres_draw(dev, p):
    """Vertical AA strip w x l between two contact rows. Silicided: the ACTres marker runs
    from contact edge to contact edge (AAres_R_4), so l is the contact to contact length.
    Unsilicided: SAB over the body (l = SAB length), contacts 0.21 from the SAB, ACTres 0.2
    past the SAB (AAres_EX_1). P+ resistors sit in an N-well (AAres_R_2)."""
    d = DRESDEV[dev]
    P = Painter()
    w, l = p['w'], p['l']
    guard, doports = int(p['guard']), int(p['doports'])
    pol = d['pol']
    diff, dct, imp = ('ndiff', 'ndc', 'nimp') if pol == 'n' else ('pdiff', 'pdc', 'pimp')
    c = R['ct']
    en = R['ct_aa_enc2']
    gap = X['sab_ct'] if d['sab'] else 0.0
    head = gap + c + en
    aab = (0, -head, w, l + head)
    P.rectb(diff, aab, 'aa')
    b1 = P.cuts(dct, en, -gap - c, w - en, -gap)
    b2 = P.cuts(dct, en, l + gap, w - en, l + gap + c)
    m1a = minarea(grow(b1, R['ct_m1_enc2']), R['m1_a'], 'down')
    m1b = minarea(grow(b2, R['ct_m1_enc2']), R['m1_a'], 'up')
    P.rectb('m1', m1a, 'm1')
    P.rectb('m1', m1b, 'm1')
    sb = None
    if d['sab']:
        e = X['sab_aa_ext']
        sb = (-e, 0, w + e, l)
        P.rectb('sab', sb)
        P.rectb('actres', grow((0, 0, w, l), X['aares_ext']))
    else:
        P.rect('actres', -X['aares_ext'], 0, w + X['aares_ext'], l)
    impb = grow(aab, X['aares_imp_enc'])
    P.rectb(imp, impb)
    outer = impb
    if guard:
        inner = bb_union(grow(impb, R['imp_tap_s']), grow(P.bb_get('m1'), R['ring_m1_s']))
        if sb:
            inner = bb_union(inner, grow(sb, X['sab_aa_s']))
        rp = 'p' if pol == 'n' else 'n'
        outer = ring(P, inner, rp, 0, 'SUB', doports)
    if pol == 'p':
        P.rectb('nwell', snapbox(bb_union(grow(aab, R['nw_aa_enc']), grow(outer, R['nw_aa_enc']) if guard else None)))
    if doports:
        P.pin('PLUS', 'm1', m1b)
        P.pin('MINUS', 'm1', m1a)
    return P


# ---------------------------------------------------------------------------------------
# N-well resistor under STI
# ---------------------------------------------------------------------------------------

def nwres_defaults(dev):
    return dict(w=2.0, l=10.0, guard=0, doports=0)


def nwres_check(dev, p, log=None):
    d = NWRESDEV[dev]
    p = dict(p)
    p.update(w=up(max(float(p['w']), d['wmin'])), l=up(max(float(p['l']), d['lmin'])))
    return p


def nwres_draw(dev, p):
    """NW strip w wide; the NW1res marker (l long, 0.2 past the NW) defines the body, the NW
    beyond it holds an N+ tap at each end whose AA is exactly 0.28 around the contacts
    (NWresSTI_EN_1) and abuts the marker."""
    P = Painter()
    w, l = p['w'], p['l']
    guard, doports = int(p['guard']), int(p['doports'])
    c = R['ct']
    e = X['nwr_ct_enc']
    nwe = R['nw_aa_enc']
    m1s = []
    taps = []
    for y0, sgn in ((0.0, -1), (l, 1)):
        # one row of contacts; AA = cut array + 0.28, AA edge on the marker edge
        if sgn < 0:
            cy1, cy2 = -e - c, -e
        else:
            cy1, cy2 = l + e, l + e + c
        cb = P.cuts('nsc', nwe + e, cy1, w - nwe - e, cy2)
        aab = grow(cb, e)
        P.rectb('nsd', aab)
        P.rectb('nimp', grow(aab, X['nwr_np_enc']), 'imp')
        mb = minarea(grow(cb, R['ct_m1_enc2']), R['m1_a'])
        P.rectb('m1', mb, 'm1')
        m1s.append(mb)
        taps.append(aab)
    nwb = (0, taps[0][1] - nwe, w, taps[1][3] + nwe)
    P.rectb('nwell', nwb)
    P.rect('nwres', -X['nwr_mk_ext'], 0, w + X['nwr_mk_ext'], l)
    if guard:
        inner = bb_union(grow(nwb, X['nwr_aa_s']), grow(P.bb_get('imp'), R['imp_tap_s']),
                         grow(P.bb_get('m1'), R['ring_m1_s']))
        ring(P, inner, 'p', 0, 'SUB', doports)
    if doports:
        P.pin('PLUS', 'm1', m1s[1])
        P.pin('MINUS', 'm1', m1s[0])
    return P


# ---------------------------------------------------------------------------------------
# MOM capacitor
# ---------------------------------------------------------------------------------------

def mom_defaults(dev):
    return dict(lf=4.0, nf=10, bm=1, tm=3, doports=0)


def mom_check(dev, p, log=None):
    p = dict(p)
    bm = min(max(int(p['bm']), 1), 4)
    tm = min(max(int(p['tm']), bm + 1), 5)
    p.update(lf=up(max(float(p['lf']), 1.0)), nf=max(int(p['nf']), 2), bm=bm, tm=tm)
    return p


def mom_props(p):
    """(lf, nf, bm, tm) of the mom_2t model (LVS: LF = finger overlap area / NF / 0.1 + 0.1)"""
    return float(p['lf']), int(p['nf']), int(p['bm']), int(p['tm'])


def mom_draw(dev, p):
    """Horizontal fingers (0.1 / 0.1) between two vertical buses (PLUS left, MINUS right) on
    every metal bm..tm; finger i of metal k is attached to the left bus when i + k - bm is
    even, else to the right one, so the fingers of adjacent metals alternate and only the
    buses overlap with vias (the recognition of the LVS deck: fingers = Mbm AND .. AND Mtm
    without vias, terminals = the overlap that encloses the vias). Markers MOMLVS1 (with
    the text momcap<bm><tm>), MOMTER and per metal MnMOM / Mn dmblk."""
    P = Painter()
    lf, nf, bm, tm = mom_props(p)
    fw, fs, se, bw = X['mom_fw'], X['mom_fs'], X['mom_end'], X['mom_bus']
    hgt = nf * fw + (nf - 1) * fs      # bus length
    sld = lf + se                      # inner edge of the right bus
    left = (-bw, 0, 0, hgt)
    right = (sld, 0, sld + bw, hgt)
    for k in range(bm, tm + 1):
        m = 'm%d' % k
        P.rectb(m, left)
        P.rectb(m, right)
        for i in range(nf):
            y = i * (fw + fs)
            if (i + k - bm) % 2 == 0:
                P.rect(m, 0, y, lf, y + fw)
            else:
                P.rect(m, se, y, sld, y + fw)
        P.rect('m%dmom' % k, 0, 0, sld, hgt)
        P.rect('m%ddmblk' % k, -bw, 0, sld + bw, hgt)
    # stacked via columns in both buses (the same positions on every level)
    v = R['v_w']
    n = ncuts(hgt - 2 * X['mom_via_y'], v, 0.11)
    span = n * v + (n - 1) * 0.11
    y0 = dn((hgt - span) / 2.0)
    for k in range(bm, tm):
        for bx in (-bw, sld):
            x = bx + X['mom_via_x']
            for j in range(n):
                y = y0 + j * (v + 0.11)
                P.rect('via%d' % k, x, y, x + v, y + v)
    full = (-bw, 0, sld + bw, hgt)
    P.rectb('momlvs1', full)
    P.rectb('momter', full)
    P.label('momcap%d%d' % (bm, tm), 'MOMLVS1', lf / 2.0, hgt / 2.0)
    if int(p['doports']):
        P.pin('PLUS', 'm%d' % bm, left)
        P.pin('MINUS', 'm%d' % bm, right)
    return P


DEVICES = {}
for _d in DRESDEV:
    DEVICES[_d] = ('dres', dres_defaults, dres_check, dres_draw)
for _d in NWRESDEV:
    DEVICES[_d] = ('nwres', nwres_defaults, nwres_check, nwres_draw)
DEVICES['mom_2t'] = ('mom', mom_defaults, mom_check, mom_draw)

SPECS = {
    'dres': [('w', 'double', 'Resistor width W (um)'),
             ('l', 'double', 'Resistor length L (um): contact to contact / SAB length'),
             ('guard', 'bool', 'Pickup ring (SUB; N+ in the NW for P+ resistors)'),
             ('doports', 'bool', 'Add pin labels (PLUS MINUS)')],
    'nwres': [('w', 'double', 'N-well width W (um)'), ('l', 'double', 'Resistor length L (NW1res) (um)'),
              ('guard', 'bool', 'Substrate pickup ring (SUB)'), ('doports', 'bool', 'Add pin labels (PLUS MINUS)')],
    'mom': [('lf', 'double', 'Finger length lf (um)'), ('nf', 'int', 'Fingers nf'),
            ('bm', 'int', 'Bottom metal (1..4)'), ('tm', 'int', 'Top metal (bm+1..5)'),
            ('doports', 'bool', 'Add pin labels (PLUS MINUS)')],
}


def test_cases():
    c = []
    for d in DRESDEV:
        lmin = DRESDEV[d]['lmin']
        c.append(('%s_min' % d, d, dict(w=0.4, l=lmin, guard=0)))
        c.append(('%s_5x' % d, d, dict(w=1.0, l=5.0, guard=0)))
        c.append(('%s_guard' % d, d, dict(w=2.0, l=4.0, guard=1)))
    c.append(('re_nwsti_2t_min', 're_nwsti_2t', dict(w=1.8, l=1.0)))
    c.append(('re_nwsti_2t_10', 're_nwsti_2t', dict(w=2.0, l=10.0)))
    c.append(('re_nwsti_2t_guard', 're_nwsti_2t', dict(w=3.0, l=20.0, guard=1)))
    for bm, tm in ((1, 2), (1, 3), (2, 3), (2, 4), (1, 5), (3, 5)):
        c.append(('mom_2t_%d%d' % (bm, tm), 'mom_2t', dict(lf=4.0, nf=10, bm=bm, tm=tm)))
    c.append(('mom_2t_min', 'mom_2t', dict(lf=1.0, nf=2, bm=1, tm=2)))
    c.append(('mom_2t_big', 'mom_2t', dict(lf=10.0, nf=51, bm=1, tm=4)))
    return c


def test_sweep(n, seed):
    import random
    rnd = random.Random(seed + 1000)
    c = []

    def r(a, b):
        x = a * (b / a) ** rnd.random()
        return _r3(round(x / 0.005) * 0.005)
    for i in range(n):
        for d, dd in DRESDEV.items():
            c.append(('%s_s%d' % (d, i), d, dict(w=r(dd['wmin'], 5.0), l=r(dd['lmin'], 30.0),
                                                 guard=rnd.choice([0, 1]))))
        c.append(('re_nwsti_2t_s%d' % i, 're_nwsti_2t', dict(w=r(1.8, 6.0), l=r(1.0, 50.0),
                                                            guard=rnd.choice([0, 1]))))
        bm = rnd.choice([1, 2, 3, 4])
        c.append(('mom_2t_s%d' % i, 'mom_2t', dict(lf=r(1.0, 10.0), nf=rnd.randint(2, 40), bm=bm,
                                                    tm=rnd.randint(bm + 1, 5))))
    return c
