"""PCell declarations (pya.PCellDeclarationHelper) of the ICS55 devices."""

try:
    import pya
except ImportError:
    import klayout.db as pya

from . import draw as D
from . import extra as E
from . import extra2 as E2
from . import rf as RF
from . import layout as L
from . import netlist as N

# parameter declarations per device kind: (name, type, description[, choices])
SPECS = {
    'mos': [('w', 'double', 'Total width W of all fingers (um)'), ('l', 'double', 'Gate length L (um)'),
            ('nf', 'int', 'Fingers nf'), ('m', 'int', 'Multiplier m (extra fingers in one ring)'),
            ('gc', 'choice', 'Gate contacts', [('top', 'top'), ('bottom', 'bottom')]),
            ('sdconn', 'bool', 'Connect sources (M1) and drains (M2)'),
            ('guard', 'bool', 'Pickup ring (bulk B)'), ('doports', 'bool', 'Add pin labels (D G S B)')],
    'diode': [('w', 'double', 'Diode AA width (um)'), ('l', 'double', 'Diode AA length (um)'),
              ('guard', 'bool', 'Pickup ring (other terminal)'), ('doports', 'bool', 'Add pin labels (PLUS MINUS)')],
    'res': [('w', 'double', 'Resistor width W (um)'), ('l', 'double', 'Resistor length L (um)'),
            ('guard', 'bool', 'Substrate pickup ring (SUB)'), ('doports', 'bool', 'Add pin labels (PLUS MINUS)')],
    'mres': [('w', 'double', 'Resistor width W (um)'), ('l', 'double', 'Marker length L (um)'),
             ('doports', 'bool', 'Add pin labels (PLUS MINUS)')],
    'tap': [('w', 'double', 'Width (inner width for rings) (um)'), ('l', 'double', 'Length (inner length for rings) (um)'),
            ('mv', 'bool', '2.5 V (inside TGOX)'), ('doports', 'bool', 'Add pin label')],
}
SPECS.update(E.SPECS)
SPECS.update(E2.SPECS)
SPECS.update(RF.SPECS)

_TYPES = {'double': pya.PCellParameterDeclaration.TypeDouble,
          'int': pya.PCellParameterDeclaration.TypeInt,
          'bool': pya.PCellParameterDeclaration.TypeBoolean,
          'choice': pya.PCellParameterDeclaration.TypeString,
          'string': pya.PCellParameterDeclaration.TypeString}

DESCRIPTIONS = {
    'nm1p2_svt_lp': 'nmos 1.2 V svt', 'nm1p2_lvt_lp': 'nmos 1.2 V lvt', 'nm1p2_hvt_lp': 'nmos 1.2 V hvt',
    'pm1p2_svt_lp': 'pmos 1.2 V svt', 'pm1p2_lvt_lp': 'pmos 1.2 V lvt', 'pm1p2_hvt_lp': 'pmos 1.2 V hvt',
    'nnat1p2_lp': 'native nmos 1.2 V', 'nm2p5_lp': 'nmos 2.5 V', 'pm2p5_lp': 'pmos 2.5 V',
    'nnat2p5_lp': 'native nmos 2.5 V', 'nmod3p3_lp': 'nmos 2.5 V overdrive 3.3 V',
    'pmod3p3_lp': 'pmos 2.5 V overdrive 3.3 V', 'nnatod3p3_lp': 'native nmos overdrive 3.3 V',
    'ptap': 'P+ substrate tap', 'ntap': 'N+ well tap (in NW)', 'pguard': 'P+ guard ring',
    'nguard': 'N+ guard ring (in NW)',
    'nm1p2_svt_rf': 'nmos 1.2 V svt, RF layout', 'nm1p2_lvt_rf': 'nmos 1.2 V lvt, RF layout',
    'nm1p2_hvt_rf': 'nmos 1.2 V hvt, RF layout', 'pm1p2_svt_rf': 'pmos 1.2 V svt, RF layout',
    'pm1p2_lvt_rf': 'pmos 1.2 V lvt, RF layout', 'pm1p2_hvt_rf': 'pmos 1.2 V hvt, RF layout',
    'ind_tm2': 'square spiral inductor, T4M2 + RDL overpass',
}


def all_devices():
    """{device: (kind, defaults, check, draw)} of every PCell"""
    devs = dict(D.DEVICES)
    devs.update(E.DEVICES)
    devs.update(E2.DEVICES)
    devs.update(RF.DEVICES)
    return devs


def _to_param(t, v):
    if t == 'bool':
        return bool(int(v)) if not isinstance(v, bool) else v
    if t == 'int':
        return int(v)
    if t == 'double':
        return float(v)
    return v


def make_pcell(dev):
    kind, dflt, check, drawf = all_devices()[dev]
    spec = SPECS[kind]
    defaults = dflt(dev)

    class _PCell(pya.PCellDeclarationHelper):
        def __init__(self):
            super(_PCell, self).__init__()
            for s in spec:
                name, t, desc = s[0], s[1], s[2]
                kw = dict(default=_to_param(t, defaults[name]))
                if t == 'choice':
                    kw['choices'] = s[3]
                self.param(name, _TYPES[t], desc, **kw)

        def _params(self):
            p = {}
            for s in spec:
                v = getattr(self, s[0])
                p[s[0]] = int(v) if s[1] == 'bool' else v
            return p

        def display_text_impl(self):
            p = self._params()
            keys = [s[0] for s in spec if s[0] not in ('doports',) and s[1] != 'bool']
            return '%s(%s)' % (dev, ' '.join('%s=%s' % (k, ('%g' % p[k]) if isinstance(p[k], float) else p[k])
                                             for k in keys))

        def coerce_parameters_impl(self):
            p = check(dev, self._params())
            for s in spec:
                setattr(self, s[0], _to_param(s[1], p[s[0]]))

        def can_create_from_shape_impl(self):
            return False

        def produce_impl(self):
            p = check(dev, self._params())
            L.insert(drawf(dev, p), self.layout, self.cell)

    _PCell.__name__ = 'PCell_' + dev
    _PCell.__doc__ = DESCRIPTIONS.get(dev, dev)
    return _PCell()


def spice(dev, p, cell=None, fmt='spice'):
    """netlist of a device with parameters p (checked first)"""
    p = all_devices()[dev][2](dev, dict(all_devices()[dev][1](dev), **p))
    if cell:
        return N.subckt(dev, p, cell, fmt)
    return N.instance(dev, p, '0', None, fmt)
