"""SPICE / CDL instance lines and subcircuits for the ICS55 PCells.

Parameter to model mapping as in hacking/magic/devices.md:
  MOS       X<n> d g s b <model> w=<total W> l= nf= mr=<m>   (ngspice, libs.tech/ngspice)
            M<n> D G S B <model> W= L= nf= m=                (CDL, the LVS decks)
  diode     D<n> anode cathode <model> area= pj=
  resistor  X<n> PLUS MINUS <model> w= l= mr=1              (ngspice subckt pins n2 n1)
  MOM       X<n> PLUS MINUS mom_2t lf= nf= bm= tm= mr=1
  RF MOS    as the core MOS it extracts as (nm1p2_svt_rf -> nm1p2_svt_lp), nf fingers
  inductor  none (ind_tm2: no inductor device in the models or the LVS decks)
`w` of a MOS is the total width of one multiplier (all fingers); the PCell draws m
multipliers as extra fingers on the same diffusion, so LVS extracts W = w * m.
"""

from .tech import MOSDEV, DIODEV, RESDEV, MRESDEV


def _u(x):
    return '%gu' % float(x)


def pins(dev, p=None):
    """terminal names in symbol / subcircuit order"""
    from . import extra2, rf
    if dev in extra2.DEVICES:
        return extra2.pins(dev, p)
    if dev in rf.DEVICES:
        return rf.pins(dev, p)
    if dev in MOSDEV:
        return ['D', 'G', 'S', 'B']
    if dev in ('ptap', 'pguard'):
        return ['SUB']
    if dev in ('ntap', 'nguard'):
        return ['WELL']
    ps = ['PLUS', 'MINUS']
    if p and int(p.get('guard', 0)) and dev not in DIODEV:
        ps.append('SUB')
    return ps


def instance(dev, p, name='0', nets=None, fmt='spice'):
    """one instance line (fmt 'spice' for ngspice, 'cdl' for LVS); None for taps"""
    from . import extra, extra2, rf
    nets = nets or pins(dev, p)
    if dev in extra2.DEVICES:
        return extra2.instance(dev, p, name, nets, fmt)
    if dev in rf.DEVICES:
        return rf.instance(dev, p, name, nets, fmt)
    if dev in MOSDEV:
        w = float(p['w'])
        if fmt == 'cdl':
            return 'M%s %s %s W=%s L=%s nf=%d m=%d' % (name, ' '.join(nets[:4]), dev, _u(w),
                                                     _u(p['l']), int(p['nf']), int(p['m']))
        return 'X%s %s %s w=%s l=%s nf=%d mr=%d' % (name, ' '.join(nets[:4]), dev, _u(w), _u(p['l']),
                                                  int(p['nf']), int(p['m']))
    if dev in DIODEV:
        w, l = float(p['w']), float(p['l'])
        a, pj = w * l, 2 * (w + l)
        key = ('AREA=%gp PJ=%gu' if fmt == 'cdl' else 'area=%gp pj=%gu') % (a, pj)
        return 'D%s %s %s %s' % (name, ' '.join(nets[:2]), dev, key)
    if dev in RESDEV or dev in MRESDEV or dev in extra.DRESDEV or dev in extra.NWRESDEV:
        if fmt == 'cdl':
            return 'X%s %s %s W=%s L=%s' % (name, ' '.join(nets[:2]), dev, _u(p['w']), _u(p['l']))
        return 'X%s %s %s w=%s l=%s mr=1' % (name, ' '.join(nets[:2]), dev, _u(p['w']), _u(p['l']))
    if dev in extra.MOMDEV:
        lf, nf, bm, tm = extra.mom_props(p)
        if fmt == 'cdl':
            return 'X%s %s mom_2t lf=%s nf=%d bm=%d tm=%d' % (name, ' '.join(nets[:2]), _u(lf), nf, bm, tm)
        return 'X%s %s mom_2t lf=%s nf=%d bm=%d tm=%d mr=1' % (name, ' '.join(nets[:2]), _u(lf), nf, bm, tm)
    return None


def subckt(dev, p, cell, fmt='spice'):
    """.subckt of one PCell instance (the cell name and its port labels)"""
    ps = pins(dev, p)
    line = instance(dev, p, '0', ps, fmt)
    head = '.SUBCKT' if fmt == 'cdl' else '.subckt'
    tail = '.ENDS' if fmt == 'cdl' else '.ends'
    body = [line] if line else []
    return '%s %s %s\n%s\n%s\n' % (head, cell, ' '.join(ps), '\n'.join(body), tail)
