"""Second set of devices without a Magic generator (the ones extra.py does not have).

  re_<x>_3t        3-terminal resistors: the 2-terminal layout plus the RESCKTLVS (metal, diffusion,
                   N-well) or RES3TPOLY (poly) marker over the resistor body and a pickup ring
                   whose label is the third terminal SUB (LVS: the well / substrate under the body)
  re_nwaa_2t / 3t  N-well resistor under AA (NW1res body, SAB with a hole per terminal)
  re_alpa_2t / 3t  Al RDL resistor (ALPADres marker on the RDL)
  dio_*            the well diodes of the vendor list (N-well / P-sub, DNW / P-sub, P-well / DNW,
                   N+ / P-well in a DNW, native N+ / P-sub)
  var1p2_npd_nw_lp, var2p5_npd_nw_lp   N-poly gate varactor in an N-well (VARAM marker)
  vnpn1p2 .. / vpnp1p2 ..  vertical BJTs, emitter 2 x 2, 5 x 5, 10 x 10 um (BJT marker)
  mom_3t           shielded MOM capacitor (RFTER marker, third terminal B)

The geometry follows the device recognition of the Calibre LVS runset (seeds, markers,
TRACE PROPERTY lists; ICsprout_CalLVS_expanded.svrf, translated into ics55.lvs) and the DRC rules
of the Calibre deck; the rule names are in the comments. Same conventions as draw.py / extra.py
(um, 5 nm grid, Painter).
"""

import math

from .draw import Painter, R, up, dn, grow, bb_union, snapbox, minarea, ring, ncuts, _r3, sn
from . import draw as D
from . import extra as E
from .tech import RESDEV, MRESDEV

# ---------------------------------------------------------------------------------------
# device tables
# ---------------------------------------------------------------------------------------

# 3-terminal resistor -> its 2-terminal base device (same body, same parameters)
RES3 = {}
for _d in RESDEV:
    RES3[_d.replace('_2t', '_3t')] = (_d, 'res3')
for _d in E.DRESDEV:
    RES3[_d.replace('_2t', '_3t')] = (_d, 'dres3')
for _d in E.NWRESDEV:
    RES3[_d.replace('_2t', '_3t')] = (_d, 'nwres3')
for _d in MRESDEV:
    RES3[_d.replace('_2t', '_3t')] = (_d, 'mres3')

NWAADEV = {'re_nwaa_2t': dict(wmin=1.8, lmin=1.0)}
ALPADEV = {'re_alpa_2t': dict(wmin=3.0, lmin=3.0)}
RES3['re_nwaa_3t'] = ('re_nwaa_2t', 'nwaa3')
RES3['re_alpa_3t'] = ('re_alpa_2t', 'alpa3')

# marker types of the 2-terminal bodies (the 3-terminal marker covers the same box)
_BODY_MARK = ('polyres', 'hrpblk', 'actres', 'nwres', 'rm1', 'rm2', 'rm3', 'rm4', 'rm5', 'rm6',
              'alpadres')

# rules (um)
Y = {
    'nwaa_aa_enc': 0.90,     # NWresAA_EN_1  AA around the resistor body
    'nwaa_ct_sab': 0.28,     # NWresAA_S_2   SAB hole edge exactly 0.28 from the CT
    'nwaa_nw_hole': 0.28,    # NWresAA_EN_3/4  NW around the SAB hole / CT
    'nwaa_np_ovl': 0.38,     # NWresAA_O_1   NP overlap of the SAB
    'nwaa_mk_ext': 0.20,     # NWresAA_EX_1  NW1res past the NW
    'nwaa_3t_ext': 0.21,     # RESCKTLVS past the NW1res body (vendor pe3t)
    'rdl_w': 3.0, 'rdl_s': 2.0,   # RDL_W_1, RDL_S_1
}


def _body_box(P):
    b = None
    for t, x1, y1, x2, y2 in P.rects:
        if t in _BODY_MARK:
            b = bb_union(b, (x1, y1, x2, y2))
    return b


# ---------------------------------------------------------------------------------------
# 3-terminal resistors
# ---------------------------------------------------------------------------------------

def res3_defaults(dev):
    base, kind = RES3[dev]
    d = _base_kind(base)[1](base)
    d['guard'] = 1
    return d


def _base_kind(base):
    if base in RESDEV:
        return (D.res_check, D.res_defaults, D.res_draw)
    if base in E.DRESDEV:
        return (E.dres_check, E.dres_defaults, E.dres_draw)
    if base in E.NWRESDEV:
        return (E.nwres_check, E.nwres_defaults, E.nwres_draw)
    if base in MRESDEV:
        return (D.mres_check, D.mres_defaults, D.mres_draw)
    if base in NWAADEV:
        return (nwaa_check, nwaa_defaults, nwaa_draw)
    if base in ALPADEV:
        return (alpa_check, alpa_defaults, alpa_draw)
    raise KeyError(base)


def res3_check(dev, p, log=None):
    base, kind = RES3[dev]
    p = dict(p)
    p.setdefault('guard', 1)
    q = _base_kind(base)[0](base, p)
    q['guard'] = int(p['guard'])
    return q


def res3_draw(dev, p):
    """the 2-terminal drawing with a pickup ring (the SUB terminal needs a net) and the
    3-terminal marker over the resistor body"""
    base, kind = RES3[dev]
    q = dict(p)
    guard = int(q.get('guard', 1))
    doports = int(q.get('doports', 0))
    if kind == 'nwaa3':
        return nwaa_draw(base, q, three=True)
    if kind == 'alpa3':
        return alpa_draw(base, q, three=True)
    if kind == 'mres3':
        P = D.mres_draw(base, q)
        if guard:
            bb = None
            for t, x1, y1, x2, y2 in P.rects:
                bb = bb_union(bb, (x1, y1, x2, y2))
            ring(P, grow(bb, 0.3), 'p', 0, 'SUB', doports)
    elif base == 're_hrpo_2t':
        # the P+ heads of the high-R body leave gaps to the ring implant (PP_S_1): ring further out
        q['guard'] = 0
        P = _base_kind(base)[2](base, q)
        if guard:
            bb = None
            for t, x1, y1, x2, y2 in P.rects:
                bb = bb_union(bb, (x1, y1, x2, y2))
            ring(P, grow(bb, 0.25), 'p', 0, 'SUB', doports)
    else:
        P = _base_kind(base)[2](base, q)
    P.rectb('res3t' if kind == 'res3' else 'resckt', _body_box(P))
    return P


def rect_minus(b, holes):
    """rectangles that make box b without the (disjoint, inside b) boxes holes"""
    x1, y1, x2, y2 = b
    out = []
    ys = sorted(set([y1, y2] + [h[1] for h in holes] + [h[3] for h in holes]))
    for ya, yb in zip(ys, ys[1:]):
        hs = sorted((h[0], h[2]) for h in holes if h[1] <= ya and h[3] >= yb)
        xa = x1
        for hx1, hx2 in hs:
            if hx1 > xa:
                out.append((xa, ya, hx1, yb))
            xa = max(xa, hx2)
        if xa < x2:
            out.append((xa, ya, x2, yb))
    return out


# ---------------------------------------------------------------------------------------
# N-well resistor under AA
# ---------------------------------------------------------------------------------------

def nwaa_defaults(dev):
    return dict(w=2.0, l=10.0, guard=0, doports=0)


def nwaa_check(dev, p, log=None):
    d = NWAADEV[dev]
    p = dict(p)
    p.update(w=up(max(float(p['w']), d['wmin'])), l=up(max(float(p['l']), d['lmin'])))
    return p


def nwaa_draw(dev, p, three=False):
    """N-well strip w wide; the NW1res marker (l long) defines the body (NW AND AA AND SAB).
    Below and above the marker one terminal each: a row of contacts in a SAB hole (hole edge
    exactly 0.28 from the cuts, NWresAA_S_2), NP 0.38 over the SAB around the hole (O_1), NW
    0.28 around the hole (EN_3 / EN_4). One AA covers the whole well, 0.9 past the body (EN_1)."""
    P = Painter()
    w, l = p['w'], p['l']
    guard, doports = int(p['guard']), int(p['doports'])
    c = R['ct']
    e = Y['nwaa_ct_sab']
    hn = Y['nwaa_np_ovl']          # NW around the hole: 0.38 (>= 0.28, EN_3 / EN_4) keeps NP inside the well
    # cut array: as many columns as fit with NW 0.28 around the hole and NP 0.38 over the SAB
    # inside the well; rows so that the SAB hole area is >= 0.8 (SAB_A_2)
    nx = max(ncuts(w - 2 * (hn + e), c, 0.11), 1)
    ny = 1
    while True:
        s_ = 0.14 if (nx >= 2 and ny >= 2 and (nx >= 3 or ny >= 3)) else 0.11
        a_ = nx * c + (nx - 1) * s_
        b_ = ny * c + (ny - 1) * s_
        if (a_ + 2 * e) * (b_ + 2 * e) >= 0.8 - 1e-9:
            break
        ny += 1
    m1s = []
    holes = []
    for sgn in (-1, 1):
        if sgn < 0:
            cy2 = -Y['nwaa_np_ovl'] - e          # hole top edge 0.38 below the body: NP stays outside
            cy1 = cy2 - b_
        else:
            cy1 = l + Y['nwaa_np_ovl'] + e
            cy2 = cy1 + b_
        x1 = (w - a_) / 2.0
        cb = P.cuts('nsc', x1, cy1, x1 + a_, cy2)
        mb = minarea(grow(cb, R['ct_m1_enc2']), R['m1_a'])
        P.rectb('m1', mb, 'm1')
        m1s.append(mb)
        holes.append(grow(cb, e))
    nwb = (0, holes[0][1] - hn, w, holes[1][3] + hn)
    P.rectb('nwell', nwb, 'nw')
    P.rect('nwres', -Y['nwaa_mk_ext'], 0, w + Y['nwaa_mk_ext'], l)
    if three:
        P.rect('resckt', -Y['nwaa_mk_ext'] - Y['nwaa_3t_ext'], 0, w + Y['nwaa_mk_ext'] + Y['nwaa_3t_ext'], l)
    # AA over the whole well, 0.9 past the body; NP in the holes (+0.38 over the SAB)
    aab = (nwb[0] - Y['nwaa_aa_enc'], nwb[1] - Y['nwaa_aa_enc'], nwb[2] + Y['nwaa_aa_enc'],
           nwb[3] + Y['nwaa_aa_enc'])
    P.rectb('nsd', aab, 'aa')
    for h in holes:
        P.rectb('nimp', grow(h, Y['nwaa_np_ovl']), 'imp')
    # SAB over the whole well with a hole per terminal
    sb = grow(nwb, Y['nwaa_np_ovl'])
    for r in rect_minus(sb, holes):
        P.rectb('sab', r, 'sab')
    if guard:
        inner = bb_union(grow(aab, 0.2), grow(P.bb_get('m1'), R['ring_m1_s']))
        ring(P, inner, 'p', 0, 'SUB', doports)
    if doports:
        P.pin('PLUS', 'm1', m1s[1])
        P.pin('MINUS', 'm1', m1s[0])
    return P


# ---------------------------------------------------------------------------------------
# Al RDL resistor
# ---------------------------------------------------------------------------------------

def alpa_defaults(dev):
    return dict(w=3.0, l=10.0, guard=0, doports=0)


def alpa_check(dev, p, log=None):
    d = ALPADEV[dev]
    p = dict(p)
    p.update(w=up(min(max(float(p['w']), d['wmin']), 35.0)), l=up(max(float(p['l']), d['lmin'])))
    return p


def alpa_draw(dev, p, three=False):
    """RDL strip with the ALPADres marker over the body (the RDL width limits 3 .. 35 um apply);
    heads of the same width above and below carry the terminals"""
    P = Painter()
    w, l = p['w'], p['l']
    doports = int(p['doports'])
    guard = int(p.get('guard', 0))
    h = up(max(w, 3.0))
    P.rect('rdl', 0, -h, w, l + h)
    P.rect('alpadres', 0, 0, w, l)
    if three and guard:
        bb = (0, -h, w, l + h)
        ring(P, grow(bb, 0.3), 'p', 0, 'SUB', doports)
    if three:
        P.rect('resckt', 0, 0, w, l)
    if doports:
        P.pin('PLUS', 'rdl', (0, l, w, l + h))
        P.pin('MINUS', 'rdl', (0, -h, w, 0))
    return P


# ---------------------------------------------------------------------------------------
# diodes (well diodes), BJTs, varactors
# ---------------------------------------------------------------------------------------

DIO2 = {
    'dio_1p2_np_psub_nt_lp': 'npsub', 'dio_2p5_np_psub_nt_lp': 'npsub',
    'dio_1p2_nw_psub_lp': 'nwsub', 'dio_1p2_dnw_psub_lp': 'dnwsub',
    'dio_1p2_pw_dnw_lp': 'pwdnw', 'dio_1p2_np_pw_dnw_lp': 'nppwdnw',
}
BJT = {}
for _t in ('vnpn', 'vpnp'):
    for _v in ('1p2', '2p5'):
        for _e in (2, 5, 10):
            BJT['%s%s_%dx_lp' % (_t, _v, _e)] = dict(pol='n' if _t == 'vnpn' else 'p', mv=_v == '2p5', e=_e)
VARDEV = {'var1p2_npd_nw_lp': dict(mv=False, lmin=0.15), 'var2p5_npd_nw_lp': dict(mv=True, lmin=0.5)}

Y.update(dict(
    nwr_gap=0.25,       # P+ pickup ring (outer edge) to the N-well ring hole
    nwr_enc=0.20,       # N-well ring: AA of the N+ tap ring to the hole / to the outer edge
    pnp_col_s=0.20,     # N-well to the collector P+ ring
    var_sd=0.18,        # outer S/D width (CT to gate 0.055 + CT + AA enclosure)
    var_sd_in=0.20,     # S/D between two gates (2 x 0.055 + CT 0.09)
))


def _dcore(P, pol, mv, w, l, guard, rterm, dterm, doports, marker='diodemk', psub=False):
    """The junction diode of dio_draw (AA w x l with CT / M1 / implant, marker, pickup ring of the other
    polarity, N-well for the P+ diode); returns (AA box, M1 box, outermost AA box (ring), well box)."""
    dct = ('mv' if mv else '') + pol + 'dic'
    imp = 'nimp' if pol == 'n' else 'pimp'
    aab = (0, 0, w, l)
    P.rectb(('mv' if mv else '') + pol + 'diode', aab, 'aa')
    ex = R['ct_aa_enc2'] if w >= 0.15 else R['ct_aa_enc']
    ey = R['ct_aa_enc2'] if l >= 0.15 else R['ct_aa_enc']
    cb = P.cuts(dct, ex, ey, w - ex, l - ey)
    mb = minarea(grow(cb, R['ct_m1_enc2']), R['m1_a'])
    P.rectb('m1', mb, 'm1')
    impb = grow(aab, R['imp_aa_enc'])
    P.rectb(imp, impb)
    P.rectb(marker, grow(aab, R['dio_mk_enc']))
    mx1, my1, mx2, my2 = mb
    ms = R['m1_s_wide'] if min(mx2 - mx1, my2 - my1) >= 1.5 else R['ring_m1_s']
    inner = bb_union(grow(impb, R['imp_tap_s']), grow(mb, ms))
    if mv:
        inner = bb_union(inner, grow(aab, R['aa_s_tg']))
    pb = None
    if psub:
        pb = grow(aab, R['psub_aa_enc'])
        P.rectb('psubmk', pb)
        inner = bb_union(inner, grow(pb, R['psub_ring_s']))
    outer = impb
    rp = 'p' if pol == 'n' else 'n'
    if guard:
        outer = ring(P, inner, rp, mv, rterm, doports)
    wellb = None
    if pol == 'p':
        e = R['nw_aa_enc_tg'] if mv else R['nw_aa_enc']
        wellb = bb_union(grow(aab, e), grow(outer, R['nw_aa_enc']))
    if mv:
        tgb = bb_union(grow(aab, R['tg_aa_enc']), grow(outer, R['nw_aa_enc']))
        if wellb:
            wellb = tgb
        if pb:
            tgb = bb_union(tgb, grow(pb, R['tg_psub_ext']))
        P.rectb('tgox', tgb)
    if wellb:
        P.rectb('nwell', wellb)
    if doports and dterm:
        P.pin(dterm, 'm1', mb)
    return aab, mb, outer, wellb


def _nw_ring(P, b, term, doports, mv=False):
    """N-well ring around box b (the hole = the isolated P-well, with a P+ tap if the caller has none)
    with an N+ tap ring in it; the deep N-well covers the hole and the inner part of the ring, the NW
    ring extends 1.0 beyond it (DNW_EN_1, DNW_O_1 0.4, DNW_S_3 0.8 across the ring); returns
    the outer NW box."""
    e = Y['nwr_enc']
    bb = grow(b, e)
    out = ring(P, bb, 'n', 0, term, doports)
    dnw = grow(out, 0.4)
    o = grow(dnw, 1.0)
    P.rectb('nwell', (o[0], o[1], o[2], b[1]))
    P.rectb('nwell', (o[0], b[3], o[2], o[3]))
    P.rectb('nwell', (o[0], b[1], b[0], b[3]))
    P.rectb('nwell', (b[2], b[1], o[2], b[3]))
    P.rectb('dnwell', dnw)
    if mv:
        P.rectb('tgox', grow(o, 0.47))
    return o


def _ptap(P, b, term, doports):
    """small P+ tap with a contact inside the hole box b (the isolated P-well: DNW_R_3); returns its M1 box"""
    a = (b[0] + 0.3, b[1] + 0.3, b[0] + 0.3 + 0.4, b[1] + 0.3 + 0.4)
    P.rectb('psd', a)
    cb = P.cuts('psc', a[0] + R['ct_aa_enc2'], a[1] + R['ct_aa_enc2'], a[2] - R['ct_aa_enc2'], a[3] - R['ct_aa_enc2'])
    mb = minarea(grow(cb, R['ct_m1_enc2']), R['m1_a'])
    P.rectb('m1', mb)
    P.rectb('pimp', grow(a, R['imp_aa_enc']))
    if doports and term:
        P.pin(term, 'm1', mb)
    return mb


def dio2_defaults(dev):
    return dict(w=0.5, l=0.5, guard=1, doports=0)


def dio2_check(dev, p, log=None):
    p = dict(p)
    k = DIO2[dev]
    # w x l is the area the LVS deck extracts (A = area, P = perimeter of the seed): the AA of the N+ / P-well
    # diodes, the N-well (nwsub), the deep N-well (dnwsub: DNW_W_1 3.0), the isolated P-well (pwdnw)
    mn = {'nwsub': 1.0, 'dnwsub': 3.0, 'pwdnw': 1.5}.get(k, 0.12)
    w = max(float(p['w']), mn)
    l = max(float(p['l']), mn)
    if w * l < 0.0384:
        l = up(0.0384 / w)
    p.update(w=up(w), l=up(l))
    return p


def dio2_draw(dev, p):
    k = DIO2[dev]
    mv = '2p5' in dev
    P = Painter()
    w, l = p['w'], p['l']
    guard, doports = int(p['guard']), int(p['doports'])
    if k == 'npsub':
        _dcore(P, 'n', mv, w, l, guard, 'PLUS', 'MINUS', doports, psub=True)
    elif k == 'nppwdnw':
        aab, mb, outer, _ = _dcore(P, 'n', False, w, l, 1, 'PLUS', 'MINUS', doports)
        _nw_ring(P, grow(outer, Y['nwr_gap']), None, 0)
    elif k == 'nwsub':
        # N-well w x l (N+ tap inside) = cathode, P+ ring in the substrate = anode
        e = Y['nwr_enc'] + R['nw_aa_enc']
        nwb = (0, 0, w, l)
        aab = grow(nwb, -e)
        P.rectb('nsd', aab, 'aa')
        cb = P.cuts('nsc', aab[0] + R['ct_aa_enc2'], aab[1] + R['ct_aa_enc2'], aab[2] - R['ct_aa_enc2'],
                    aab[3] - R['ct_aa_enc2'])
        mb = minarea(grow(cb, R['ct_m1_enc2']), R['m1_a'])
        P.rectb('m1', mb, 'm1')
        P.rectb('nimp', grow(aab, R['imp_aa_enc']))
        P.rectb('nwell', nwb)
        dm = grow(nwb, R['dio_mk_enc'])
        P.rectb('diodemk', dm)
        if guard:
            ring(P, grow(dm, Y['pnp_col_s']), 'p', 0, 'PLUS', doports)
        if doports:
            P.pin('MINUS', 'm1', mb)
    else:
        # DNW: N-well ring in a deep N-well, a P+ tap in the isolated P-well (the hole).
        # dnwsub: w x l = DNW, P+ ring in the substrate = anode, ring tap = cathode (the hole tap floats);
        # pwdnw: w x l = the isolated P-well, its tap = anode, ring tap = cathode
        if k == 'pwdnw':
            hole = (0, 0, w, l)
            aab = grow(hole, -0.3)
            P.rectb('psd', aab, 'aa')
            ex = R['ct_aa_enc2']
            cb = P.cuts('psc', aab[0] + ex, aab[1] + ex, aab[2] - ex, aab[3] - ex)
            mb = minarea(grow(cb, R['ct_m1_enc2']), R['m1_a'])
            P.rectb('m1', mb, 'm1')
            P.rectb('pimp', grow(aab, R['imp_aa_enc']))
            if doports:
                P.pin('PLUS', 'm1', mb)
        else:
            d0 = Y['nwr_enc'] + R['tap_w'] + 0.4     # hole edge to the DNW edge
            hole = (d0, d0, w - d0, l - d0)
            _ptap(P, hole, None, 0)
        o = _nw_ring(P, hole, 'MINUS', doports)
        dnwb = [r for r in P.rects if r[0] == 'dnwell'][0][1:]
        if k == 'dnwsub':
            P.rectb('diodemk', grow(dnwb, R['dio_mk_enc']))
            if guard:
                ring(P, grow(o, Y['pnp_col_s']), 'p', 0, 'PLUS', doports)
        else:
            P.rectb('diodemk', grow(hole, -0.1))
    return P


def bjt_defaults(dev):
    return dict(guard=1, doports=0)


def bjt_check(dev, p, log=None):
    return dict(p)


def bjt_draw(dev, p):
    d = BJT[dev]
    P = Painter()
    e, mv = float(d['e']), d['mv']
    doports = int(p['doports'])
    if d['pol'] == 'p':
        # emitter P+ in an N-well (base: N+ ring), collector: P+ ring of the substrate
        aab, mb, outer, wellb = _dcore(P, 'p', mv, e, e, 1, 'B', 'E', doports, marker='bjtmk')
        ring(P, grow(wellb, Y['pnp_col_s']), 'p', mv, 'C', doports)
    else:
        # emitter N+ in the isolated P-well (base: P+ ring), collector: N-well ring / DNW
        aab, mb, outer, wellb = _dcore(P, 'n', mv, e, e, 1, 'B', 'E', doports, marker='bjtmk')
        o = _nw_ring(P, grow(outer, Y['nwr_gap']), 'C', doports, mv)
    return P


def mom3_defaults(dev):
    return dict(lf=4.0, nf=10, bm=1, tm=3, shielding=1, doports=0)


def mom3_check(dev, p, log=None):
    q = E.mom_check(dev, p)
    sh = int(p.get('shielding', 1))
    q['shielding'] = sh if sh in (0, 1, 2) else 1
    if q['shielding'] == 2:      # the LVS deck knows a metal shield for MET2 / MET3 only
        q['bm'], q['tm'] = 2, 3
    elif (q['bm'], q['tm']) not in ((1, 2), (1, 3), (2, 3)):
        q['bm'], q['tm'] = 1, 3
    return q


def mom3_draw(dev, p):
    """mom_2t body + the RFTER marker (LVS: 3-terminal MOM). shielding (= the model parameter): 1 poly
    plate under the capacitor (text mom_wips on MOMLVS1, B = poly), 2 M1 plate (text mom_wims; MOM on
    M2 / M3 only), 0 none (B = the substrate, P+ pickup ring)."""
    P = E.mom_draw('mom_2t', p)
    xs = [r for r in P.rects if r[0] == 'momlvs1'][0]
    box = xs[1:]
    P.rectb('rfter', box)
    sh = p['shielding']
    cx, cy = (box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0
    doports = int(p['doports'])
    if sh == 1:
        P.rectb('poly', box)
        P.label('mom_wips', 'MOMLVS1', cx, cy)
        if doports:
            P.label('B', 'POLY', cx, cy)
    elif sh == 2:
        P.rectb('m1', box)
        P.label('mom_wims', 'MOMLVS1', cx, cy)
        if doports:
            P.label('B', 'MET1', cx, cy)
    else:
        ring(P, grow(box, 0.5), 'p', 0, 'B', doports)
    return P


def var_defaults(dev):
    return dict(wr=2.0, lr=0.5, nf=1, guard=0, doports=0)


def var_check(dev, p, log=None):
    p = dict(p)
    d = VARDEV[dev]
    p.update(wr=up(max(float(p['wr']), 0.3)), lr=up(max(float(p['lr']), d['lmin'])),
             nf=max(int(p['nf']), 1))
    return p


def var_draw(dev, p):
    """Accumulation varactor: nf poly fingers (gate = PLUS) across one N+ AA in an N-well (S/D = MINUS),
    NP over everything, VARAM over the gates."""
    d = VARDEV[dev]
    P = Painter()
    wr, lr, nf = p['wr'], p['lr'], int(p['nf'])
    guard, doports = int(p['guard']), int(p['doports'])
    mv = d['mv']
    gs0 = R['ct_gate_s_mv'] if mv else R['ct_gate_s']
    sdo = gs0 + 0.09 + 0.03
    sdi = 2 * gs0 + 0.09
    # x positions
    xs, x = [], sdo
    for i in range(nf):
        xs.append((x, x + lr))
        x += lr + (sdi if i < nf - 1 else sdo)
    X = x
    aab = (0, 0, X, wr)
    P.rectb('nsd', aab, 'aa')
    ext, ph = R['po_ext'], 0.17
    by1 = wr + ext
    for (a, b) in xs:
        P.rect('poly', a, -ext, b, by1 + ph)
    bar = (xs[0][0], by1, xs[-1][1], by1 + ph)
    P.rectb('poly', bar)
    en = R['ct_aa_enc2']
    # contacts on the S/D regions (left, between, right) joined by an M1 bus below the AA
    gs = R['ct_gate_s_mv'] if mv else R['ct_gate_s']
    sd = [(0, xs[0][0])] + [(xs[i][1], xs[i + 1][0]) for i in range(nf - 1)] + [(xs[-1][1], X)]
    busy = -ext - 0.2
    stripes = []
    for (a, b) in sd:
        cx1 = en if a == 0 else a + gs
        cx2 = X - en if b == X else b - gs
        cb = P.cuts('nsc', cx1, en, cx2, wr - en)
        if cb is None:
            continue
        mb = grow((cb[0], cb[1], cb[2], cb[3]), R['ct_m1_enc2'])
        P.rectb('m1', (mb[0], busy, mb[2], mb[3]), 'm1')
        stripes.append(mb)
    P.rectb('m1', (stripes[0][0], busy, stripes[-1][2], busy + 0.17), 'm1')
    cp = P.cuts('pc', bar[0] + R['ct_po_enc2'] if bar[2] - bar[0] > 0.3 else bar[0] + R['ct_po_enc'],
                bar[1] + R['ct_po_enc2'], bar[2] - (R['ct_po_enc2'] if bar[2] - bar[0] > 0.3 else R['ct_po_enc']),
                bar[3] - R['ct_po_enc2'])
    if cp:
        mp = minarea(grow(cp, R['ct_m1_enc2']), R['m1_a'])
        P.rectb('m1', mp, 'm1')
    impb = grow((0, -ext, X, bar[3]), 0.16)
    P.rectb('nimp', impb)
    P.rect('varam', xs[0][0] - 0.1, -0.05, xs[-1][1] + 0.1, wr + 0.05)
    nwb = grow(bb_union(impb, (0, busy, X, busy + 0.17)), R['nw_aa_enc_tg'] if mv else 0.2)
    P.rectb('nwell', nwb)
    outer = nwb
    if mv:
        P.rectb('tgox', grow(nwb, 0.0))
    if guard:
        outer = ring(P, grow(nwb, Y['pnp_col_s']), 'p', mv, 'SUB', doports)
    if doports:
        P.pin('PLUS', 'm1', mp)
        P.pin('MINUS', 'm1', (stripes[0][0], busy, stripes[-1][2], busy + 0.17))
    return P


# ---------------------------------------------------------------------------------------
# registry
# ---------------------------------------------------------------------------------------

DEVICES = {}
for _d in RES3:
    DEVICES[_d] = ('res3', res3_defaults, res3_check, res3_draw)
for _d in NWAADEV:
    DEVICES[_d] = ('nwres', nwaa_defaults, nwaa_check, nwaa_draw)
for _d in ALPADEV:
    DEVICES[_d] = ('alpa', alpa_defaults, alpa_check, alpa_draw)

for _d in DIO2:
    DEVICES[_d] = ('diode', dio2_defaults, dio2_check, dio2_draw)
for _d in BJT:
    DEVICES[_d] = ('bjt', bjt_defaults, bjt_check, bjt_draw)
for _d in VARDEV:
    DEVICES[_d] = ('var', var_defaults, var_check, var_draw)
DEVICES['mom_3t'] = ('mom3', mom3_defaults, mom3_check, mom3_draw)

SPECS = {
    'alpa': [('w', 'double', 'Resistor width W (um)'), ('l', 'double', 'Resistor length L (um)'),
             ('doports', 'bool', 'Add pin labels (PLUS MINUS)')],
    'mom3': [('lf', 'double', 'Finger length lf (um)'), ('nf', 'int', 'Fingers nf'),
             ('bm', 'int', 'Bottom metal (1..2)'), ('tm', 'int', 'Top metal (2..3)'),
             ('shielding', 'int', 'Shield: 0 none (B = substrate), 1 poly, 2 metal (MET1, bm 2 / tm 3)'),
             ('doports', 'bool', 'Add pin labels (PLUS MINUS B)')],
    'bjt': [('guard', 'bool', 'Pickup rings (always drawn)'), ('doports', 'bool', 'Add pin labels (C B E)')],
    'var': [('wr', 'double', 'Gate width WR (um)'), ('lr', 'double', 'Gate length LR (um)'),
            ('nf', 'int', 'Fingers NF'), ('guard', 'bool', 'Substrate pickup ring (SUB)'),
            ('doports', 'bool', 'Add pin labels (PLUS MINUS)')],
    'res3': [('w', 'double', 'Resistor width W (um)'), ('l', 'double', 'Resistor length L (um)'),
             ('guard', 'bool', 'Pickup ring (SUB, the third terminal)'),
             ('doports', 'bool', 'Add pin labels (PLUS MINUS SUB)')],
}


def test_cases():
    c = []
    for d, (b, kind) in RES3.items():
        if kind == 'res3':
            bd = RESDEV[b]
            c.append(('%s_min' % d, d, dict(w=bd['wmin'], l=bd['lmin'])))
            c.append(('%s_5x' % d, d, dict(w=1.0 if not bd['hrp'] else 2.0, l=5.0)))
        elif kind == 'dres3':
            bd = E.DRESDEV[b]
            c.append(('%s_min' % d, d, dict(w=bd['wmin'], l=bd['lmin'])))
            c.append(('%s_5x' % d, d, dict(w=1.0, l=5.0)))
        elif kind == 'nwres3':
            c.append(('%s_min' % d, d, dict(w=1.8, l=1.0)))
            c.append(('%s_10' % d, d, dict(w=2.0, l=10.0)))
        elif kind == 'mres3':
            bd = MRESDEV[b]
            c.append(('%s_min' % d, d, dict(w=bd['wmin'], l=bd['wmin'])))
            c.append(('%s_10' % d, d, dict(w=max(1.0, bd['wmin']), l=10.0)))
        elif kind == 'nwaa3':
            c.append(('%s_min' % d, d, dict(w=1.8, l=1.0)))
            c.append(('%s_10' % d, d, dict(w=2.0, l=10.0)))
        elif kind == 'alpa3':
            c.append(('%s_min' % d, d, dict(w=3.0, l=3.0)))
            c.append(('%s_10' % d, d, dict(w=5.0, l=10.0)))
    c.append(('re_nwaa_2t_min', 're_nwaa_2t', dict(w=1.8, l=1.0)))
    c.append(('re_nwaa_2t_10', 're_nwaa_2t', dict(w=2.0, l=10.0)))
    c.append(('re_nwaa_2t_guard', 're_nwaa_2t', dict(w=3.0, l=20.0, guard=1)))
    c.append(('re_alpa_2t_min', 're_alpa_2t', dict(w=3.0, l=3.0)))
    c.append(('re_alpa_2t_10', 're_alpa_2t', dict(w=5.0, l=10.0)))
    for d in DIO2:
        mn = {'nwsub': 1.0, 'dnwsub': 3.0, 'pwdnw': 1.5}.get(DIO2[d], 0.5)
        c.append(('%s_min' % d, d, dict(w=mn, l=mn)))
        c.append(('%s_big' % d, d, dict(w=mn + 1.5, l=mn + 3.0)))
    for d in BJT:
        c.append(('bjt_' + d, d, {}))
    for sh, bm, tm in ((1, 1, 2), (1, 1, 3), (1, 2, 3), (2, 2, 3), (0, 1, 3), (0, 1, 2)):
        c.append(('mom_3t_%s_%d%d' % ({0: 'none', 1: 'poly', 2: 'metal'}[sh], bm, tm), 'mom_3t',
                  dict(lf=4.0, nf=10, bm=bm, tm=tm, shielding=sh)))
    c.append(('mom_3t_poly_min', 'mom_3t', dict(lf=1.0, nf=2, bm=1, tm=2, shielding=1)))
    for d in VARDEV:
        c.append(('%s_min' % d, d, dict(wr=1.0, lr=VARDEV[d]['lmin'], nf=1)))
        c.append(('%s_nf4' % d, d, dict(wr=2.0, lr=0.5 if not VARDEV[d]['mv'] else 1.0, nf=4)))
    return c


# ---------------------------------------------------------------------------------------
# netlists
# ---------------------------------------------------------------------------------------

def _u(x):
    return '%gu' % float(x)


def pins(dev, p=None):
    if dev in RES3:
        return ['PLUS', 'MINUS', 'SUB']
    if dev in BJT:
        return ['C', 'B', 'E']
    if dev == 'mom_3t':
        return ['PLUS', 'MINUS', 'B']
    return ['PLUS', 'MINUS']


def stub(dev):
    """pins of the empty device stub the CDL needs for Calibre / KLayout LVS"""
    if dev in RES3:
        return 'POS NEG SUB'
    if dev in BJT:
        return 'C B E'
    if dev == 'mom_3t':
        return 'PLUS MINUS B'
    return 'POS NEG'


def instance(dev, p, name, nets, fmt):
    if dev in RES3 or dev in NWAADEV or dev in ALPADEV:
        n = len(pins(dev))
        if fmt == 'cdl':
            return 'X%s %s %s W=%s L=%s' % (name, ' '.join(nets[:n]), dev, _u(p['w']), _u(p['l']))
        return 'X%s %s %s w=%s l=%s mr=1' % (name, ' '.join(nets[:n]), dev, _u(p['w']), _u(p['l']))
    if dev in DIO2:
        w, l = float(p['w']), float(p['l'])
        key = ('AREA=%gp PJ=%gu' if fmt == 'cdl' else 'area=%gp pj=%gu') % (w * l, 2 * (w + l))
        return 'D%s %s %s %s' % (name, ' '.join(nets[:2]), dev, key)
    if dev in BJT:
        a = BJT[dev]['e'] ** 2
        if fmt == 'cdl':
            return 'Q%s %s %s AREA=%gp' % (name, ' '.join(nets[:3]), dev, a)
        # the models (1.2 V and 2.5 V) are subcircuits c b e
        return 'X%s %s %s mismod_bjt=0' % (name, ' '.join(nets[:3]), dev)
    if dev == 'mom_3t':
        lf, nf, bm, tm = E.mom_props(p)
        sh = int(p['shielding'])
        mr = '' if fmt == 'cdl' else ' mr=1'
        return 'X%s %s mom_3t lf=%s nf=%d bm=%d tm=%d shielding=%d%s' % (name, ' '.join(nets[:3]), _u(lf), nf, bm, tm, sh, mr)
    if dev in VARDEV:
        if fmt == 'cdl':
            return 'X%s %s %s wr=%s lr=%s nf=%d' % (name, ' '.join(nets[:2]), dev, _u(p['wr']), _u(p['lr']), int(p['nf']))
        return 'X%s %s %s wr=%s lr=%s nf=%d mr=1' % (name, ' '.join(nets[:2]), dev, _u(p['wr']), _u(p['lr']), int(p['nf']))
    return None


def test_sweep(n, seed):
    return []
