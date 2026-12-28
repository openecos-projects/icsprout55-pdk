"""RF devices: multi-finger RF MOS layout and a square spiral inductor (T4M2 + RDL).

Adapted from ics55_rf_mos.py and ics55_ind.py of the icsprout55-pdk KLayout PCells by Yan Lu
(Copyright 2026 Yan Lu; Licensed under the Apache License, Version 2.0, you may not use those
files except in compliance with the License; http://www.apache.org/licenses/LICENSE-2.0;
distributed on an "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND).
This is a modified rewrite in the style of draw.py, not a copy. Changes against the source:
  RF MOS  w is the total width (as every MOS here), the Vt flavours of the core 1.2 V devices,
          minimum defaults; poly contact heads, gate M1 bus and implants from the rule table R
          (the implant now covers the gate poly and its contact heads: NP_EN_3 / PP_EN_3 and
          PO_R_2 fired on the source geometry); the M2 S / D rails sit directly on the via rows
          outside the active (no separate M2 straps, no M2 over the gate bus); the body bar is
          replaced by the pickup ring of the other MOS generators (guard).
  inductor  Manhattan square spiral (no 45 degree corners: off-grid vertices, a T4M2_S_1 marker,
          and Magic draws it with the same rectangles); the inner tap pad sits inside the turn
          (outer edge flush with the trace, so any w / s >= the T4M2 rules is legal); terminal A
          is a plain T4M2 pad (no RDL / RV); the patterned ground shield is P+ AA stripes in four
          quadrants, perpendicular to the spiral segments above them, ending at the diagonals
          and tied together by a contacted P+ pickup ring (terminal B) instead of parallel
          stripes with an uncontacted ring; no poly shield option; markers reduced to the ones
          the vendor decks read (INDALL, DMYBLK; INDVIA / INDDMY / NOSHRINK are read by
          neither the DRC nor the LVS deck for an inductor, see hacking/magic/devices.md).

The two devices also have a Magic generator (libs.tech/magic/ics55.tcl, same procedures and
coordinates). INDALL (302/12) and DMYBLK (359/12) are above GDS layer 255 and drawn by the
KLayout PCell only. Units um, 5 nm grid, Painter types as in draw.py.
"""

import math

from .draw import Painter, R, up, dn, grow, bb_union, snapbox, minarea, ncuts, ring, _r3
from .tech import MOSDEV

# ---------------------------------------------------------------------------------------
# RF MOS
# ---------------------------------------------------------------------------------------

# RF layout of the core 1.2 V MOS -> the model it extracts as (no separate RF model or LVS
# recognition: the vendor LVS deck declares RFSDLVS / RF5TERLVS / RF6TERLVS but never uses them)
RFMOS = {}
for _d in ('nm1p2_svt_lp', 'nm1p2_lvt_lp', 'nm1p2_hvt_lp', 'pm1p2_svt_lp', 'pm1p2_lvt_lp',
           'pm1p2_hvt_lp'):
    RFMOS[_d.replace('_lp', '_rf')] = _d

F = {
    'sd_in': 0.30,     # S/D between two gates (gate pitch l + 0.30, source geometry)
    'sd_end': 0.24,    # outer S/D
    'm1_sd': 0.20,     # M1 strap over a contact column (0.055 around the 0.09 cut)
    'via_y': 0.135,    # via1 rows outside the AA: AA edge to the via
    'gbus_y': 0.50,    # gate M1 bus: AA edge to the bus (D strap end to bus 0.22)
    'gbus_h': 0.22,    # gate M1 bus height
    'gbus_enc': 0.06,  # gate M1 bus past the outer gate cuts
    'rail_h': 0.20,    # M2 S / D rail height (0.055 around the via)
}


def rfmos_defaults(dev):
    d = MOSDEV[RFMOS[dev]]
    return dict(w=d['wmin'], l=d['lmin'], nf=1, gc='top', sdswap=0, guard=1, doports=0)


def rfmos_check(dev, p, log=None):
    d = MOSDEV[RFMOS[dev]]
    p = dict(p)
    nf = min(max(1, int(p['nf'])), 128)
    l = up(min(max(float(p['l']), d['lmin']), 100.0))
    fw = dn(float(p['w']) / nf)
    if fw < d['wmin']:
        fw = d['wmin']
    p.update(l=l, w=_r3(fw * nf), nf=nf)
    if p.get('gc') not in ('top', 'both'):
        p['gc'] = 'top'
    return p


def rfmos_draw(dev, p):
    """nf vertical gates on one AA (gate pitch l + 0.30, outer S/D 0.24), one contact column per
    S/D under a 0.2 M1 strap; the strap of every source runs to a via row below the AA, every
    drain to a via row above it, and an M2 rail on each via row joins them (S below, D above).
    Gate contact heads above the AA (gc both: also below) joined by an M1 bus 0.5 from the AA.
    sdswap 1: the leftmost diffusion is a drain. Implant, Vt implant, pickup ring, N-well as
    mos_draw."""
    d = MOSDEV[RFMOS[dev]]
    P = Painter()
    l = p['l']
    nf = int(p['nf'])
    fw = dn(p['w'] / float(nf))
    both = p['gc'] == 'both'
    swap = int(p['sdswap'])
    guard = int(p['guard'])
    doports = int(p['doports'])
    if d['pol'] == 'n':
        diff, dct, imp = 'ndiff', 'ndc', 'nimp'
    else:
        diff, dct, imp = 'pdiff', 'pdc', 'pimp'
    c = R['ct']
    sdi = F['sd_in']
    sde = F['sd_end']
    pitch = l + sdi
    aax2 = 2 * sde + nf * l + (nf - 1) * sdi
    P.rect(diff, 0, 0, aax2, fw, 'aa')
    hw = max(l, c + 2 * R['ct_po_enc'])
    hh = c + 2 * R['ct_po_enc2']
    ho = F['gbus_y'] + (F['gbus_h'] - hh) / 2.0     # AA edge to the contact head
    ybot = -(ho + hh) if both else -R['po_ext']
    gct = []
    gcb = []
    for i in range(nf):
        gx1 = sde + i * pitch
        gx2 = gx1 + l
        P.rect('poly', gx1, ybot, gx2, fw + ho + hh, 'poly')
        P.rect(d['gate'], gx1, 0, gx2, fw)
        gm = (gx1 + gx2) / 2.0
        hx1 = dn(gm - hw / 2.0)
        cx1 = dn(gm - c / 2.0)
        P.rect('poly', hx1, fw + ho, hx1 + hw, fw + ho + hh, 'poly')
        gct.append((cx1, fw + ho + R['ct_po_enc2']))
        if both:
            P.rect('poly', hx1, -ho - hh, hx1 + hw, -ho, 'poly')
            gcb.append((cx1, -ho - hh + R['ct_po_enc2']))
    gbars = []
    for cs, by1 in ((gct, fw + F['gbus_y']), (gcb, -F['gbus_y'] - F['gbus_h'])):
        if not cs:
            continue
        gb = (cs[0][0] - F['gbus_enc'], by1, cs[-1][0] + c + F['gbus_enc'], by1 + F['gbus_h'])
        gb = minarea(gb, R['m1_a'], 'x')
        P.rectb('m1', gb, 'm1')
        gbars.append(gb)
        for x, y in cs:
            P.rect('pc', x, y, x + c, y + c)

    # S/D contact columns, M1 straps to the via rows
    ny = max(1, ncuts(fw - 2 * R['ct_aa_enc'], c, R['ct_s']))
    span = ny * c + (ny - 1) * R['ct_s']
    cy0 = dn((fw - span) / 2.0)
    e = (F['m1_sd'] - c) / 2.0
    ev = (F['rail_h'] - R['v_w']) / 2.0
    vys = -F['via_y'] - R['v_w']
    vyd = fw + F['via_y']
    cols = {'S': [], 'D': []}
    dcuts = []
    for k in range(nf + 1):
        if k == 0:
            xc = sde / 2.0
        elif k == nf:
            xc = aax2 - sde / 2.0
        else:
            xc = sde + k * pitch - sdi / 2.0
        cx = dn(xc - c / 2.0)
        net = 'S' if (k % 2 == 0) != bool(swap) else 'D'
        sy1 = cy0 - R['ct_m1_enc2']
        sy2 = cy0 + span + R['ct_m1_enc2']
        if net == 'S':
            vy = vys
            sy1 = vy - e
        else:
            vy = vyd
            sy2 = vy + R['v_w'] + e
        P.rect('m1', cx - e, sy1, cx + c + e, sy2, 'm1')
        P.rect('via1', cx, vy, cx + R['v_w'], vy + R['v_w'])
        cols[net].append(cx)
        for j in range(ny):
            y = cy0 + j * (c + R['ct_s'])
            dcuts.append((cx, y))
    rails = {}
    for net, vy in (('S', vys), ('D', vyd)):
        xs = cols[net]
        rb = (xs[0] - e, vy - ev, xs[-1] + c + e, vy + R['v_w'] + ev)
        rb = minarea(rb, R['m2_a'], 'x')
        P.rectb('m2', rb, 'm2')
        rails[net] = rb
    for x, y in dcuts:
        P.rect(dct, x, y, x + c, y + c)

    aab = (0, 0, aax2, fw)
    exs = max(R['imp_aa_enc'], R['imp_gate_sd'] - sde)
    impb = bb_union(grow(aab, exs, R['imp_gate_po']), grow(P.bb_get('poly'), R['imp_po_enc']))
    impb = snapbox(impb)
    P.rectb(imp, impb, 'imp')
    for vt in d['vt']:
        P.rectb(vt, impb)
    inner = bb_union(impb, grow(P.bb_get('m1'), R['ring_m1_s']), grow(P.bb_get('m2'), 0))
    inner = grow(inner, R['imp_tap_s'])
    outer = impb
    if guard:
        outer = ring(P, inner, 'p' if d['pol'] == 'n' else 'n', 0, 'B', doports)
    if d['pol'] == 'p':
        wellb = bb_union(grow(aab, R['nw_aa_enc']), grow(outer, R['nw_aa_enc']))
        P.rectb('nwell', snapbox(wellb))
    if doports:
        P.pin('G', 'm1', gbars[0])
        P.pin('S', 'm2', rails['S'])
        P.pin('D', 'm2', rails['D'])
    return P


# ---------------------------------------------------------------------------------------
# spiral inductor
# ---------------------------------------------------------------------------------------

INDDEV = {'ind_tm2': {}}

K = {
    'rv': 3.0,          # RV_W_1 fixed RDL via size
    'rv_s': 3.0,        # RV_S_1
    'rv_enc': 1.5,      # RV_EN_1_2 (T4M2) / RV_EN_3_4 (RDL)
    'pad_l': 12.0,      # transition pad: two RVs (RV_R_1 redundant RV) along the pad
    'pad_w': 6.0,       # one RV across
    'pad_gap': 2.5,     # spiral outer edge to the terminal pads
    'hole': 25.0,       # minimum inner hole (inner edge of the last turn to the centre)
    'pgs_m': 4.0,       # shield past the spiral outer edge
    'pgs_g': 0.5,       # shield stripe end to the quadrant diagonal (x ps)
    'psub_m': 1.0,      # PSUB past the shield ring
    'mark_m': 8.0,      # INDALL / DMYBLK past the drawing
    'w_min': 0.4, 'w_max': 20.0,   # T4M2_W_1 (the 20 um limit is waived in INDALL; kept)
    's_min': 0.5,       # T4M2_S_2 (wide metal space; T4M2_S_1 is 0.4)
}


def _upg(x, g):
    """x rounded up to a multiple of g"""
    return _r3(math.ceil(x / g - 1e-6) * g)


def ind_defaults(dev):
    return dict(nt=2.0, dout=0.0, w=4.0, s=2.0, pgs=1, pgsw=1.0, pgss=1.0, doports=0)


def ind_check(dev, p, log=None):
    """turns in quarter steps 2 .. 8; w, s on 0.01 with w + s a multiple of 0.02 (the turns
    step by (w + s) / 4); dout on 0.02 and at least what the turns and the inner hole need"""
    p = dict(p)
    n = int(math.floor(float(p['nt']) * 4 + 0.5))
    n = min(max(n, 8), 32)
    w = _upg(min(max(float(p['w']), K['w_min']), K['w_max']), 0.01)
    s = _upg(max(float(p['s']), K['s_min']), 0.01)
    if int(math.floor((w + s) / 0.01 + 0.5)) % 2:
        s = _r3(s + 0.01)
    nt = n / 4.0
    dmin = 2 * (nt * (w + s) + w + K['hole'])
    dout = _upg(max(float(p['dout']), dmin), 0.02)
    pgsw = _upg(max(float(p['pgsw']), 0.3), 0.01)
    pgss = _upg(max(float(p['pgss']), 0.3), 0.01)
    p.update(nt=nt, w=w, s=s, dout=dout, pgs=int(p['pgs']), pgsw=pgsw, pgss=pgss)
    return p


def ind_estimate_nh(p):
    """modified Wheeler estimate of a square spiral (Mohan et al. 1999), nH; not an EM result"""
    dout = p['dout']
    din = max(1.0, dout - 2.0 * p['nt'] * (p['w'] + p['s']))
    davg = 0.5 * (dout + din)
    rho = (dout - din) / (dout + din)
    return 2.34 * 4e-7 * math.pi * p['nt'] ** 2 * davg * 1e-6 / (1.0 + 2.75 * rho) * 1e9


def ind_draw(dev, p):
    """Square spiral on T4M2 (Magic m6), centred on the origin, outer size dout. It starts at
    (dout / 2, 0) on the right and turns counter-clockwise inwards, each leg a quarter pitch
    closer to the centre. Terminal A (PLUS): straight T4M2 lead to the right to a 12 x 6 pad.
    Terminal B (MINUS): a 12 x 6 tap pad with two RVs at the inner end (inside the last turn),
    an RDL (m7) overpass across the turns to a T4M2 + RDL pad with two RVs outside the spiral.
    pgs 1: P+ AA shield stripes (width pgsw, space pgss) in four quadrants, perpendicular to the
    legs above, on a contacted P+ pickup ring (terminal B), PSUB over the shield. INDALL and
    DMYBLK over everything."""
    P = Painter()
    w, s = p['w'], p['s']
    H = p['dout'] / 2.0
    pt = w + s
    n = int(math.floor(p['nt'] * 4 + 0.5))
    hw = w / 2.0
    h0 = H - hw
    d = [h0 - i * pt / 4.0 for i in range(n + 1)]
    pts = [(d[0], 0.0)]
    for i in range(n):
        k = i % 4
        if k == 0:
            pts.append((d[i], d[i + 1]))
        elif k == 1:
            pts.append((-d[i + 1], d[i]))
        elif k == 2:
            pts.append((-d[i], -d[i + 1]))
        else:
            pts.append((d[i + 1], -d[i]))
    for i in range(n):
        ax, ay = pts[i]
        bx, by = pts[i + 1]
        P.rect('m6', min(ax, bx) - hw, min(ay, by) - hw, max(ax, bx) + hw, max(ay, by) + hw)
    pl, pw = K['pad_l'], K['pad_w']
    po = H + K['pad_gap']
    # terminal A
    pwa = max(pw, w)
    P.rect('m6', h0, -hw, po, hw)
    pada = (po, -pwa / 2.0, po + pl, pwa / 2.0)
    P.rectb('m6', pada)
    # terminal B: u = direction of the last leg, v = its outward normal (the exit side)
    k = (n - 1) % 4
    U = ((0, 1), (-1, 0), (0, -1), (1, 0))[k]
    V = ((1, 0), (0, 1), (-1, 0), (0, -1))[k]
    ex, ey = pts[-1]
    eu = ex * U[0] + ey * U[1]
    ev = ex * V[0] + ey * V[1]

    def box(cu, cv, hu, hv):
        x = cu * U[0] + cv * V[0]
        y = cu * U[1] + cv * V[1]
        hx = abs(U[0]) * hu + abs(V[0]) * hv
        hy = abs(U[1]) * hu + abs(V[1]) * hv
        return (x - hx, y - hy, x + hx, y + hy)

    tu = eu + hw - pl / 2.0        # tap pad ends with the trace end
    tv = ev + hw - pw / 2.0        # outer edge flush with the trace (towards the previous turn)
    bv = po + pl / 2.0             # pad B centre along the exit direction
    ro = (K['rv_s'] + K['rv']) / 2.0
    tap = box(tu, tv, pl / 2.0, pw / 2.0)
    padb = box(tu, bv, pw / 2.0, pl / 2.0)
    over = box(tu, (tv + bv) / 2.0, pw / 2.0, (bv - tv) / 2.0)
    P.rectb('m6', tap)
    P.rectb('m6', padb)
    P.rectb('m7', tap)
    P.rectb('m7', over)
    P.rectb('m7', padb)
    hr = K['rv'] / 2.0
    for cu, cv in ((tu - ro, tv), (tu + ro, tv), (tu, bv - ro), (tu, bv + ro)):
        P.rectb('via6', box(cu, cv, hr, hr))
    # patterned ground shield
    if int(p['pgs']):
        sh = H + K['pgs_m']
        sw, ss = p['pgsw'], p['pgss']
        sp = sw + ss
        g = ss * K['pgs_g']
        m = int(math.floor((sh - sw / 2.0) / sp + 1e-9))
        for j in range(-m, m + 1):
            c0 = j * sp
            x0 = abs(c0) + sw / 2.0 + g
            if x0 > sh - sw:
                continue
            a, b = c0 - sw / 2.0, c0 + sw / 2.0
            P.rect('psd', x0, a, sh, b)
            P.rect('psd', -sh, a, -x0, b)
            P.rect('psd', a, x0, b, sh)
            P.rect('psd', a, -sh, b, -x0)
        ie = R['imp_tap_enc']
        P.rect('pimp', -sh - ie, -sh - ie, sh + ie, sh + ie)
        outer = ring(P, (-sh, -sh, sh, sh), 'p', 0, 'B', int(p['doports']))
        P.rectb('psubmk', grow(outer, K['psub_m']))
    bb = None
    for t, x1, y1, x2, y2 in P.rects:
        bb = bb_union(bb, (x1, y1, x2, y2))
    mk = grow(bb, K['mark_m'])
    P.rectb('indall', mk)
    P.rectb('dmyblk', mk)
    if int(p['doports']):
        P.pin('PLUS', 'm6', pada)
        P.pin('MINUS', 'm6', padb)
    return P


# ---------------------------------------------------------------------------------------
# registry, netlists
# ---------------------------------------------------------------------------------------

DEVICES = {}
for _d in RFMOS:
    DEVICES[_d] = ('rfmos', rfmos_defaults, rfmos_check, rfmos_draw)
for _d in INDDEV:
    DEVICES[_d] = ('ind', ind_defaults, ind_check, ind_draw)

SPECS = {
    'rfmos': [('w', 'double', 'Total width W of all fingers (um)'), ('l', 'double', 'Gate length L (um)'),
              ('nf', 'int', 'Fingers nf'),
              ('gc', 'choice', 'Gate contacts', [('top', 'top'), ('both', 'both')]),
              ('sdswap', 'bool', 'Drain on the leftmost diffusion (swap S / D)'),
              ('guard', 'bool', 'Pickup ring (bulk B)'), ('doports', 'bool', 'Add pin labels (D G S B)')],
    'ind': [('nt', 'double', 'Turns (quarter steps, 2 .. 8)'),
            ('dout', 'double', 'Outer spiral size (um; 0 = smallest)'),
            ('w', 'double', 'T4M2 trace width (um)'), ('s', 'double', 'T4M2 turn space (um)'),
            ('pgs', 'bool', 'Patterned ground shield (P+ AA, ring = B)'),
            ('pgsw', 'double', 'Shield stripe width (um)'), ('pgss', 'double', 'Shield stripe space (um)'),
            ('doports', 'bool', 'Add pin labels (PLUS MINUS [B])')],
}


def pins(dev, p=None):
    if dev in RFMOS:
        return ['D', 'G', 'S', 'B']
    if p is not None and int(p.get('pgs', 1)):
        return ['PLUS', 'MINUS', 'B']
    return ['PLUS', 'MINUS']


def instance(dev, p, name, nets, fmt):
    """RF MOS: the instance of the model it extracts as; inductor: None (neither the vendor
    LVS deck nor the models have an inductor: the spiral is a wire between PLUS and MINUS)"""
    if dev in RFMOS:
        model = RFMOS[dev]
        w = float(p['w'])
        if fmt == 'cdl':
            return 'M%s %s %s W=%gu L=%gu nf=%d m=1' % (name, ' '.join(nets[:4]), model, w, float(p['l']),
                                                       int(p['nf']))
        return 'X%s %s %s w=%gu l=%gu nf=%d mr=1' % (name, ' '.join(nets[:4]), model, w, float(p['l']),
                                                    int(p['nf']))
    return None


def test_cases():
    """the cases live in hacking/magic/testing/devices_test.py (both generators draw them)"""
    return []


def test_sweep(n, seed):
    return []
