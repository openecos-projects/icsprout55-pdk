"""Device drawing of the ICS55 PCells (pure Python, no KLayout needed).

A line by line port of the Magic generators in libs.tech/magic/ics55.tcl: every
`<dev>_check` / `<dev>_draw` procedure has its counterpart here, painting the same Magic
types at the same coordinates; `Painter.layers()` turns them into GDS layers the way the
Magic cifoutput does. The two generators are thereby polygon identical, which
hacking/klayout_pcells/pcells_test.py checks (XOR against the Magic GDS).

Units: um. Every coordinate is snapped to the 5 nm grid like the Tcl code (sn / up / dn).
"""

import math

from .tech import R, TYPES, PINLAYER, MOSDEV, DIODEV, RESDEV, MRESDEV

GRID = 0.005


def _r3(x):
    # the Tcl helpers return "%.3f" strings; re-parsing them gives this value
    return float('%.3f' % x)


def sn(x):
    """nearest grid point (Tcl round: half away from zero)"""
    q = x / GRID
    q = math.floor(q + 0.5) if q >= 0 else -math.floor(-q + 0.5)
    return _r3(q * GRID)


def up(x):
    return _r3(math.ceil(x / GRID - 1e-6) * GRID)


def dn(x):
    return _r3(math.floor(x / GRID + 1e-6) * GRID)


def grow(b, d, dy=None):
    if not b:
        return None
    if dy is None:
        dy = d
    x1, y1, x2, y2 = b
    return (x1 - d, y1 - dy, x2 + d, y2 + dy)


def bb_union(*bs):
    r = None
    for b in bs:
        if not b:
            continue
        if r is None:
            r = tuple(b)
            continue
        r = (min(r[0], b[0]), min(r[1], b[1]), max(r[2], b[2]), max(r[3], b[3]))
    return r


def snapbox(b):
    """outward snap of a box (dn the lower, up the upper corner)"""
    return (dn(b[0]), dn(b[1]), up(b[2]), up(b[3]))


def ncuts(length, c, s):
    n = int(math.floor((length + s + 1e-6) / (c + s)))
    return max(n, 0)


def minarea(b, a, d=None):
    """grow a metal rectangle in its long direction (or x if square) until area >= a"""
    x1, y1, x2, y2 = b
    w = x2 - x1
    h = y2 - y1
    if w * h >= a - 1e-9:
        return b
    if d is None:
        d = 'x' if w >= h else 'y'
    if d == 'x':
        need = up(a / h)
        e = up((need - w) / 2.0)
        return (x1 - e, y1, x2 + e, y2)
    if d == 'up':
        return (x1, y1, x2, y1 + up(a / w))
    if d == 'down':
        return (x1, y2 - up(a / w), x2, y2)
    need = up(a / w)
    e = up((need - h) / 2.0)
    return (x1, y1 - e, x2, y2 + e)


class Painter:
    """Collects rectangles per Magic type (snapped to the grid) and the port labels."""

    def __init__(self):
        self.rects = []     # (type, x1, y1, x2, y2) in um, snapped
        self.pins = []      # (name, metal type, box)
        self.texts = []     # (text, GDS layer name, x, y): labels that are not ports
        self.bbox = {}

    def rect(self, t, x1, y1, x2, y2, cls=None):
        x1, y1, x2, y2 = sn(x1), sn(y1), sn(x2), sn(y2)
        if x2 <= x1 or y2 <= y1:
            return
        self.rects.append((t, x1, y1, x2, y2))
        if cls:
            self.bb_add(cls, x1, y1, x2, y2)

    def rectb(self, t, b, cls=None):
        self.rect(t, b[0], b[1], b[2], b[3], cls)

    def bb_add(self, cls, x1, y1, x2, y2):
        self.bbox[cls] = bb_union(self.bbox.get(cls), (x1, y1, x2, y2))

    def bb_get(self, cls):
        return self.bbox.get(cls)

    def pin(self, name, t, b):
        self.pins.append((name, t, (sn(b[0]), sn(b[1]), sn(b[2]), sn(b[3]))))

    def label(self, text, layer, x, y):
        self.texts.append((text, layer, sn(x), sn(y)))

    def cuts(self, ctype, x1, y1, x2, y2, c=0.09, s=0.11, sarr=0.14):
        """contact cuts centred in the cut-centre region; array space for >= 3 x 2 arrays"""
        w = x2 - x1
        h = y2 - y1
        nx = ncuts(w, c, s)
        ny = ncuts(h, c, s)
        if nx < 1 or ny < 1:
            return None
        if nx >= 2 and ny >= 2 and (nx >= 3 or ny >= 3):
            s = sarr
            nx = ncuts(w, c, s)
            ny = ncuts(h, c, s)
            if nx >= 2 and ny >= 2 and nx < 3 and ny < 3:
                s = 0.11  # 2 x 2 does not need the array space
        sx = nx * c + (nx - 1) * s
        sy = ny * c + (ny - 1) * s
        ox = dn(x1 + (w - sx) / 2.0)
        oy = dn(y1 + (h - sy) / 2.0)
        for i in range(nx):
            for j in range(ny):
                cx = ox + i * (c + s)
                cy = oy + j * (c + s)
                self.rect(ctype, cx, cy, cx + c, cy + c)
        return (ox, oy, ox + sx, oy + sy)

    def layers(self):
        """{GDS layer name: [(x1, y1, x2, y2) in nm]} and the labels
        [(text, layer name, x, y, pin box)] in nm."""
        out = {}
        for t, x1, y1, x2, y2 in self.rects:
            box = (int(round(x1 * 1000)), int(round(y1 * 1000)),
                   int(round(x2 * 1000)), int(round(y2 * 1000)))
            for lay in TYPES[t]:
                lst = out.setdefault(lay, [])
                if box not in lst:  # cuts painted twice (as in the Tcl code) count once
                    lst.append(box)
        labels = []
        for name, t, b in self.pins:
            box = tuple(int(round(v * 1000)) for v in b)
            lay = PINLAYER[t]
            out.setdefault(lay + 'pin', []).append(box)
            # label at the centre, truncated toward zero like Magic
            labels.append((name, lay, int((box[0] + box[2]) / 2), int((box[1] + box[3]) / 2), box))
        for text, lay, x, y in self.texts:
            labels.append((text, lay, int(round(x * 1000)), int(round(y * 1000)), None))
        return out, labels


# ---------------------------------------------------------------------------------------
# pickup ring
# ---------------------------------------------------------------------------------------

def ring(P, b, pol, mv, term=None, doports=0):
    """Pickup ring around box b (the inner edge of the ring AA is b); returns its outer box."""
    tw = R['tap_w']
    if pol == 'p':
        dt, ct, imp = ('mvpsd', 'mvpsc', 'pimp') if mv else ('psd', 'psc', 'pimp')
    else:
        dt, ct, imp = ('mvnsd', 'mvnsc', 'nimp') if mv else ('nsd', 'nsc', 'nimp')
    x1, y1, x2, y2 = dn(b[0]), dn(b[1]), up(b[2]), up(b[3])
    X1, Y1, X2, Y2 = x1 - tw, y1 - tw, x2 + tw, y2 + tw
    sides = [(X1, Y1, X2, y1), (X1, y2, X2, Y2), (X1, y1, x1, y2), (x2, y1, X2, y2)]
    for s in sides:
        P.rectb(dt, s, 'ring')
        P.rectb('m1', s, 'ringm1')
    e = R['imp_tap_enc']
    P.rect(imp, X1 - e, Y1 - e, X2 + e, y1 + e)
    P.rect(imp, X1 - e, y2 - e, X2 + e, Y2 + e)
    P.rect(imp, X1 - e, y1 - e, x1 + e, y2 + e)
    P.rect(imp, x2 - e, y1 - e, X2 + e, y2 + e)
    en = R['ct_aa_enc2']
    P.cuts(ct, X1 + en, Y1 + en, X2 - en, y1 - en)
    P.cuts(ct, X1 + en, y2 + en, X2 - en, Y2 - en)
    cy1 = y1 - en + R['ct_s']
    cy2 = y2 + en - R['ct_s']
    P.cuts(ct, X1 + en, cy1, x1 - en, cy2)
    P.cuts(ct, x2 + en, cy1, X2 - en, cy2)
    if doports and term:
        P.pin(term, 'm1', sides[1])
    return (X1, Y1, X2, Y2)


# ---------------------------------------------------------------------------------------
# MOSFET
# ---------------------------------------------------------------------------------------

def mos_defaults(dev):
    d = MOSDEV[dev]
    return dict(w=d['wmin'], l=d['lmin'], nf=1, m=1, gc='top', sdconn=1, guard=1, doports=0)


def mos_check(dev, p, log=None):
    d = MOSDEV[dev]
    p = dict(p)
    l = float(p['l'])
    w = float(p['w'])
    nf = max(1, int(p['nf']))
    m = max(1, int(p['m']))
    if l < d['lmin']:
        l = d['lmin']
    if l > 100.0:
        l = 100.0
    l = up(l)
    fw = dn(w / nf)
    if fw < d['wmin']:
        fw = d['wmin']
    if d['nat'] and fw > 100.0:
        fw = 100.0
    p.update(l=l, w=_r3(fw * nf), nf=nf, m=m)
    if p.get('gc') not in ('top', 'bottom'):
        p['gc'] = 'top'
    return p


def mos_draw(dev, p):
    d = MOSDEV[dev]
    P = Painter()
    l = p['l']
    nf = p['nf']
    m = p['m']
    fw = dn(p['w'] / float(nf))
    flip = p['gc'] == 'bottom'
    sdconn = int(p['sdconn'])
    guard = int(p['guard'])
    doports = int(p['doports'])
    mv = d['ox'] == 'mv'
    nfing = nf * m
    if d['pol'] == 'n':
        diff, dct, imp = ('mvndiff', 'mvndc', 'nimp') if mv else ('ndiff', 'ndc', 'nimp')
    else:
        diff, dct, imp = ('mvpdiff', 'mvpdc', 'pimp') if mv else ('pdiff', 'pdc', 'pimp')
    c = R['ct']
    ctg = R['ct_gate_s_mv'] if mv else R['ct_gate_s']
    sdin = 2 * ctg + c
    sdend = R['ct_aa_enc2'] + c + ctg
    pitch = l + sdin
    aax2 = 2 * sdend + nfing * l + (nfing - 1) * sdin
    gext = R['po_ext_nat'] if d['nat'] else R['po_ext']
    hh = c + 2 * R['ct_po_enc2']
    hgap = R['po_head_gap']
    if d['nat']:
        hgap = max(hgap, R['po_ext_nat'] - hh + 0.01)
    hw = max(l, c + 2 * R['ct_po_enc'])

    def Y(y):
        return fw - y if flip else y

    def R4(t, x1, y1, x2, y2, cls=None):
        a, b = Y(y1), Y(y2)
        P.rect(t, x1, min(a, b), x2, max(a, b), cls)

    def B4(x1, y1, x2, y2):
        a, b = Y(y1), Y(y2)
        return (x1, min(a, b), x2, max(a, b))

    R4(diff, 0, 0, aax2, fw, 'aa')
    gcuts = []
    for i in range(nfing):
        gx1 = sdend + i * pitch
        gx2 = gx1 + l
        R4('poly', gx1, -gext, gx2, fw + hgap, 'poly')
        R4(d['gate'], gx1, 0, gx2, fw)
        gm = (gx1 + gx2) / 2.0
        hx1 = dn(gm - hw / 2.0)
        hx2 = hx1 + hw
        hy1 = fw + hgap
        R4('poly', hx1, hy1, hx2, hy1 + hh, 'poly')
        cx1 = dn(gm - c / 2.0)
        cy1 = hy1 + R['ct_po_enc2']
        gcuts.append((cx1, cy1, cx1 + c, cy1 + c))
    gx1, gy1 = gcuts[0][0], gcuts[0][1]
    gx2, gy2 = gcuts[-1][2], gcuts[-1][3]
    gbar = (gx1 - R['ct_m1_enc2'], gy1, gx2 + R['ct_m1_enc2'], gy2)
    gbar = minarea(gbar, R['m1_a'], 'x')
    R4('m1', *gbar, cls='m1')
    for g in gcuts:
        R4('pc', *g)

    ny = ncuts(fw - 2 * R['ct_aa_enc'], c, R['ct_s'])
    span = ny * c + (ny - 1) * R['ct_s']
    cy0 = dn((fw - span) / 2.0)
    strips = []
    dcuts = []
    for k in range(nfing + 1):
        if k == 0:
            cx = R['ct_aa_enc2']
        else:
            cx = sdend + (k - 1) * pitch + l + ctg
        sy1 = cy0 - R['ct_m1_enc2']
        sy2 = cy0 + span + R['ct_m1_enc2']
        strips.append((cx, sy1, cx + c, sy2))
        for j in range(ny):
            y = cy0 + j * (c + R['ct_s'])
            dcuts.append((cx, y, cx + c, y + c))
    eol = R['m1_eol_s']
    strips = [minarea(s, R['m1_a'], 'down') for s in strips]
    sbar = dbar = None
    if sdconn:
        dbot = strips[0][1]
        for s in strips:
            dbot = min(dbot, s[1])
        by2 = dbot - eol
        by1 = by2 - 0.12
        sx1 = strips[0][0]
        sx2 = strips[2 * (nfing // 2)][2]
        sbar = minarea((sx1, by1, sx2, by2), R['m1_a'], 'x')
        R4('m1', *sbar, cls='m1')
        for k in range(nfing + 1):
            x1, y1, x2, y2 = strips[k]
            if k % 2 == 0:
                R4('m1', x1, by1, x2, y2, 'm1')
            else:
                R4('m1', x1, y1, x2, y2, 'm1')
        vy1 = cy0
        vy2 = cy0 + R['v_w']
        dx1 = dx2 = None
        for k in range(1, nfing + 1, 2):
            x1 = strips[k][0]
            R4('via1', x1, vy1, x1 + R['v_w'], vy2)
            if dx1 is None:
                dx1 = x1
            dx2 = x1 + R['v_w']
        dbar = (dx1 - R['v_m2_enc2'], vy1 - R['v_m2_enc'], dx2 + R['v_m2_enc2'], vy2 + R['v_m2_enc'])
        dbar = minarea(dbar, R['m2_a'], 'x')
        R4('m2', *dbar, cls='m2')
    else:
        for s in strips:
            R4('m1', *s, cls='m1')
    for dc in dcuts:
        R4(dct, *dc)

    aab = B4(0, 0, aax2, fw)
    exs = max(R['imp_aa_enc'], R['imp_gate_sd'] - sdend)
    impb = bb_union(grow(aab, exs, R['imp_gate_po']), grow(P.bb_get('poly'), R['imp_po_enc']))
    impb = snapbox(impb)
    P.rectb(imp, impb, 'imp')
    for vt in d['vt']:
        P.rectb(vt, impb)
    inner = bb_union(impb, grow(P.bb_get('m1'), R['ring_m1_s']), grow(P.bb_get('m2'), 0))
    if mv:
        inner = bb_union(inner, grow(aab, R['aa_s_tg'] - R['imp_tap_s']))
    psb = None
    if d['nat']:
        psb = grow(aab, R['psub_aa_enc'])
        P.rectb('psubmk', psb)
        inner = bb_union(inner, grow(psb, R['psub_ring_s']))
    inner = grow(inner, R['imp_tap_s'])
    outer = grow(impb, 0)
    if guard:
        rp = 'p' if d['pol'] == 'n' else 'n'
        outer = ring(P, inner, rp, mv, 'B', doports)
    wellb = None
    if d['pol'] == 'p':
        e = R['nw_aa_enc_tg'] if mv else R['nw_aa_enc']
        wellb = bb_union(grow(aab, e), grow(outer, R['nw_aa_enc']))
    if mv:
        tgb = bb_union(grow(aab, R['tg_aa_enc']), impb, grow(outer, R['nw_aa_enc']))
        if d['nat']:
            tgb = bb_union(tgb, grow(psb, R['tg_psub_ext']))
        if wellb:
            tgb = bb_union(tgb, wellb)
            wellb = tgb
        tgb = snapbox(tgb)
        P.rectb('tgox', tgb)
        if d['od']:
            P.rectb('odmk', tgb)
    if wellb:
        P.rectb('nwell', snapbox(wellb))
    if doports:
        P.pin('G', 'm1', B4(*gbar))
        if sdconn:
            P.pin('S', 'm1', B4(*sbar))
            P.pin('D', 'm2', B4(*dbar))
        else:
            P.pin('S', 'm1', B4(*strips[0]))
            P.pin('D', 'm1', B4(*strips[1]))
    return P


# ---------------------------------------------------------------------------------------
# junction diode
# ---------------------------------------------------------------------------------------

def dio_defaults(dev):
    return dict(w=0.5, l=0.5, guard=1, doports=0)


def dio_check(dev, p, log=None):
    p = dict(p)
    w = max(float(p['w']), 0.12)
    l = max(float(p['l']), 0.12)
    if w * l < 0.0384:  # ACT_A_1
        l = up(0.0384 / w)
    p.update(w=up(w), l=up(l))
    return p


def dio_draw(dev, p):
    d = DIODEV[dev]
    P = Painter()
    w, l = p['w'], p['l']
    guard, doports = int(p['guard']), int(p['doports'])
    mv = d['ox'] == 'mv'
    dct = d['type'].replace('diode', 'dic')
    imp = 'nimp' if d['pol'] == 'n' else 'pimp'
    aab = (0, 0, w, l)
    P.rectb(d['type'], aab, 'aa')
    ex = R['ct_aa_enc2'] if w >= 0.15 else R['ct_aa_enc']
    ey = R['ct_aa_enc2'] if l >= 0.15 else R['ct_aa_enc']
    cb = P.cuts(dct, ex, ey, w - ex, l - ey)
    mb = minarea(grow(cb, R['ct_m1_enc2']), R['m1_a'])
    P.rectb('m1', mb, 'm1')
    impb = grow(aab, R['imp_aa_enc'])
    P.rectb(imp, impb)
    for vt in d['vt']:
        P.rectb(vt, impb)
    P.rectb('diodemk', grow(aab, R['dio_mk_enc']))
    mx1, my1, mx2, my2 = mb
    ms = R['m1_s_wide'] if min(mx2 - mx1, my2 - my1) >= 1.5 else R['ring_m1_s']
    inner = bb_union(grow(impb, R['imp_tap_s']), grow(mb, ms))
    if mv:
        inner = bb_union(inner, grow(aab, R['aa_s_tg']))
    outer = impb
    rp = 'p' if d['pol'] == 'n' else 'n'
    rterm = 'PLUS' if d['pol'] == 'n' else 'MINUS'
    dterm = 'MINUS' if d['pol'] == 'n' else 'PLUS'
    if guard:
        outer = ring(P, inner, rp, mv, rterm, doports)
    wellb = None
    if d['pol'] == 'p':
        e = R['nw_aa_enc_tg'] if mv else R['nw_aa_enc']
        wellb = bb_union(grow(aab, e), grow(outer, R['nw_aa_enc']))
    if mv:
        tgb = bb_union(grow(aab, R['tg_aa_enc']), grow(outer, R['nw_aa_enc']))
        if wellb:
            wellb = tgb
        P.rectb('tgox', tgb)
    if wellb:
        P.rectb('nwell', wellb)
    if doports:
        P.pin(dterm, 'm1', mb)
    return P


# ---------------------------------------------------------------------------------------
# poly resistor
# ---------------------------------------------------------------------------------------

def res_defaults(dev):
    d = RESDEV[dev]
    return dict(w=2.0 if d['hrp'] else 1.0, l=10.0 if d['hrp'] else 5.0, guard=0, doports=0)


def res_check(dev, p, log=None):
    d = RESDEV[dev]
    p = dict(p)
    w = up(max(float(p['w']), d['wmin']))
    l = up(max(float(p['l']), d['lmin']))
    if d['sab']:
        sw = w + 2 * 0.21  # SAB_A_1: SAB area >= 0.8
        if sw * l < 0.8:
            l = up(0.8 / sw)
    p.update(w=w, l=l)
    return p


def res_draw(dev, p):
    d = RESDEV[dev]
    P = Painter()
    w, l = p['w'], p['l']
    guard, doports = int(p['guard']), int(p['doports'])
    c = R['ct']
    e2 = R['ct_po_enc2']
    gap = R['sab_ct_s'] if d['sab'] else 0.0
    head = gap + c + e2
    py1 = -head
    py2 = l + head
    P.rect('poly', 0, py1, w, py2, 'poly')
    P.rect(d['type'], 0, 0, w, l)
    ex = e2
    b1 = P.cuts('pc', ex, -gap - c, w - ex, -gap)
    b2 = P.cuts('pc', ex, l + gap, w - ex, l + gap + c)
    m1a = minarea(grow(b1, R['ct_m1_enc2']), R['m1_a'], 'down')
    m1b = minarea(grow(b2, R['ct_m1_enc2']), R['m1_a'], 'up')
    P.rectb('m1', m1a, 'm1')
    P.rectb('m1', m1b, 'm1')
    pb = (0, py1, w, py2)
    sb = None
    if d['sab']:
        sb = (-R['sab_po_ext'], 0, w + R['sab_po_ext'], l)
        if d['hrp']:
            sb = (-R['hrp_sab_ext'], 0, w + R['hrp_sab_ext'], l)
        P.rectb('sab', sb)
        if not d['hrp']:
            P.rectb('polyres', sb)
    else:
        P.rect('polyres', -R['pores_ext'], 0, w + R['pores_ext'], l)
    if d['hrp']:
        P.rect('hrpblk', 0, 0, w, l)
        hb = grow(pb, R['hrp_enc'])
        P.rectb('hrp', hb)
        pe = R['imp_po_enc']
        P.rect('pimp', -pe, py1 - pe, w + pe, R['hrp_pp_ovl'])
        P.rect('pimp', -pe, l - R['hrp_pp_ovl'], w + pe, py2 + pe)
        impb = bb_union(hb, grow(pb, pe))
    else:
        impb = bb_union(grow(pb, R['imp_po_enc']), (-R['res_imp_enc'], 0, w + R['res_imp_enc'], l))
        P.rectb(d['imp'], impb)
    if guard:
        inner = bb_union(grow(impb, R['imp_tap_s']), grow(P.bb_get('m1'), R['ring_m1_s']),
                         grow(pb, R['po_aa_s']))
        if d['sab']:
            inner = bb_union(inner, grow(sb, R['sab_ct_s']))
        ring(P, inner, 'p', 0, 'SUB', doports)
    if doports:
        P.pin('PLUS', 'm1', m1b)
        P.pin('MINUS', 'm1', m1a)
    return P


# ---------------------------------------------------------------------------------------
# metal resistor
# ---------------------------------------------------------------------------------------

def mres_defaults(dev):
    d = MRESDEV[dev]
    return dict(w=max(1.0, d['wmin']), l=10.0, doports=0)


def mres_check(dev, p, log=None):
    d = MRESDEV[dev]
    p = dict(p)
    p.update(w=up(max(float(p['w']), d['wmin'])), l=up(max(float(p['l']), d['wmin'])))
    return p


def mres_draw(dev, p):
    d = MRESDEV[dev]
    P = Painter()
    w, l = p['w'], p['l']
    h = up(max(w, 0.5, d['amin'] / w))
    P.rect(d['met'], 0, -h, w, 0)
    P.rect(d['type'], 0, 0, w, l)
    P.rect(d['met'], 0, l, w, l + h)
    if int(p['doports']):
        P.pin('PLUS', d['met'], (0, l, w, l + h))
        P.pin('MINUS', d['met'], (0, -h, w, 0))
    return P


# ---------------------------------------------------------------------------------------
# taps and guard rings
# ---------------------------------------------------------------------------------------

def tap_defaults(dev):
    return dict(w=0.5, l=0.5, mv=0, doports=0)


def tap_check(dev, p, log=None):
    p = dict(p)
    mn = 0.5 if dev.endswith('guard') else 0.15
    w = up(max(float(p['w']), mn))
    l = up(max(float(p['l']), mn))
    if not dev.endswith('guard') and w * l < 0.0384:
        l = up(0.0384 / w)
    p.update(w=w, l=l)
    return p


def tap_draw(dev, p):
    P = Painter()
    w, l = p['w'], p['l']
    mv, doports = int(p['mv']), int(p['doports'])
    pol = 'p' if dev[0] == 'p' else 'n'
    term = 'SUB' if pol == 'p' else 'WELL'
    if dev.endswith('guard'):
        outer = ring(P, (0, 0, w, l), pol, mv, term, doports)
    else:
        if pol == 'p':
            dt, ct, imp = ('mvpsd', 'mvpsc', 'pimp') if mv else ('psd', 'psc', 'pimp')
        else:
            dt, ct, imp = ('mvnsd', 'mvnsc', 'nimp') if mv else ('nsd', 'nsc', 'nimp')
        aab = (0, 0, w, l)
        P.rectb(dt, aab)
        en = R['ct_aa_enc2']
        cb = P.cuts(ct, en, en, w - en, l - en)
        mb = minarea(grow(cb, R['ct_m1_enc']), R['m1_a'])
        P.rectb('m1', mb)
        P.rectb(imp, grow(aab, R['imp_tap_enc']))
        outer = aab
        if doports:
            P.pin(term, 'm1', mb)
    if pol == 'n':
        wb = grow(outer, R['nw_aa_enc'])
        x1, y1, x2, y2 = wb
        if x2 - x1 < R['nw_w']:
            wb = grow(wb, (R['nw_w'] - (x2 - x1)) / 2.0, 0)
        x1, y1, x2, y2 = wb
        if y2 - y1 < R['nw_w']:
            wb = grow(wb, 0, (R['nw_w'] - (y2 - y1)) / 2.0)
        wb = snapbox(wb)
        P.rectb('nwell', wb)
        if mv:
            P.rectb('tgox', wb)
    elif mv:
        P.rectb('tgox', grow(outer, R['nw_aa_enc']))
    return P


# ---------------------------------------------------------------------------------------
# device registry
# ---------------------------------------------------------------------------------------

def _kinds():
    k = {}
    for d in MOSDEV:
        k[d] = ('mos', mos_defaults, mos_check, mos_draw)
    for d in DIODEV:
        k[d] = ('diode', dio_defaults, dio_check, dio_draw)
    for d in RESDEV:
        k[d] = ('res', res_defaults, res_check, res_draw)
    for d in MRESDEV:
        k[d] = ('mres', mres_defaults, mres_check, mres_draw)
    for d in ('ptap', 'ntap', 'pguard', 'nguard'):
        k[d] = ('tap', tap_defaults, tap_check, tap_draw)
    return k


DEVICES = _kinds()


def params(dev, **kw):
    """defaults of dev, overridden by kw, checked (ics55::params)"""
    kind, dflt, check, _ = DEVICES[dev]
    p = dflt(dev)
    p.update(kw)
    return check(dev, p)


def draw(dev, **kw):
    """Painter with the device drawn (ics55::draw)"""
    p = params(dev, **kw)
    return DEVICES[dev][3](dev, p)
