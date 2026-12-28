"""ICS55 (ICsprout 55LLULP 1P6M) KLayout PCell library.

The KLayout counterpart of the Magic device generators (libs.tech/magic/ics55.tcl): the
same devices, parameter names and geometry (drawing ported 1:1, draw.py), plus devices
Magic has no extraction for (extra.py, extra2.py) and the RF devices (rf.py). Registered as library "ICS55" for technology
"ics55" by tech/pymacros/ics55_pcells.lym (KLayout GUI), or from a script:

    import ics55_pycell_lib
    lib = ics55_pycell_lib.register()          # pya.Library "ICS55"
    cell = layout.create_cell("nm1p2_svt_lp", "ICS55", {"w": 1.0, "l": 0.06, "nf": 2})

See hacking/klayout_pcells/README.md.
"""

try:
    import pya
except ImportError:
    import klayout.db as pya

from .pcells import all_devices, make_pcell, spice  # noqa: F401
from . import draw, extra, extra2, netlist, rf, tech  # noqa: F401

LIBNAME = 'ICS55'
TECHNOLOGY = 'ics55'


class ICS55Library(pya.Library):
    def __init__(self):
        super(ICS55Library, self).__init__()
        self.description = 'ICS55 devices (icsprout55 OpenPDK)'
        for dev in sorted(all_devices()):
            self.layout().register_pcell(dev, make_pcell(dev))
        try:
            self.technology = TECHNOLOGY
        except Exception:
            pass
        self.register(LIBNAME)


_lib = None


def register():
    """create (once) and register the library; returns it"""
    global _lib
    if _lib is None:
        _lib = ICS55Library()
    return _lib
