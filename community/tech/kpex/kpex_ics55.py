#!/usr/bin/env python3
"""
kpex (KLayout-PEX, https://github.com/iic-jku/klayout-pex) with the ICS55 technology.

kpex only knows the PDKs bundled with it (enum klayout_pex.pdk_config.PDK). This launcher adds the
member ICS55 = 'ics55' at run time, pointing at the files next to this script:

    ics55_tech.pb.json         technology (layers, LVS layer names, process stack, R / C, devices)
    tech/ics55/catalog.pb.json the scenarios typ (default), rcworst, rcbest (--corner)
    ics55_kpex.lvs             LVS wrapper around ../klayout/tech/ics55.lvs (names the layers)

and then runs the normal kpex command line, so `--pdk ics55` works like any bundled PDK and the
bundled PDKs stay available. Tested with klayout-pex 0.11.1 (hacking/kpex/install.sh).
"""
from __future__ import annotations

import os
import sys
from functools import cached_property

HERE = os.path.dirname(os.path.realpath(__file__))

from klayout_pex import pdk_config  # noqa: E402
from klayout_pex.pdk_config import PDK, PDKConfig  # noqa: E402

ICS55_NAME = 'ics55'


def _register_ics55():
    if ICS55_NAME in PDK._value2member_map_:
        return
    member = str.__new__(PDK, ICS55_NAME)
    member._name_ = 'ICS55'
    member._value_ = ICS55_NAME
    member.__objclass__ = PDK
    PDK._member_map_['ICS55'] = member
    PDK._value2member_map_[ICS55_NAME] = member
    PDK._member_names_.append('ICS55')
    if hasattr(PDK, '_add_member_'):
        pass  # not needed: lookups go through the maps above
    type.__setattr__(PDK, 'ICS55', member)

    original = PDK.__dict__['config'].func

    def config(self) -> PDKConfig:
        if self.value == ICS55_NAME:
            return PDKConfig(name=self,
                             pex_lvs_script_path=os.path.join(HERE, 'ics55_kpex.lvs'),
                             tech_pb_json_path=os.path.join(HERE, f"{ICS55_NAME}_tech.pb.json"))
        return original(self)

    prop = cached_property(config)
    prop.__set_name__(PDK, 'config')
    type.__setattr__(PDK, 'config', prop)


def _log_resolver_errors():
    """kpex 0.11 reports only the number of PEX25D scene errors ('1 error(s) while resolving the
    file'): print each diagnostic to stderr as well."""
    try:
        from klayout_pex.pex25d import resolver
    except ImportError:
        return
    original = resolver.Resolver.diagnose

    def diagnose(self, code, message, *args, **kwargs):
        print(f"PEX25D {code}: {message}", file=sys.stderr)
        return original(self, code, message, *args, **kwargs)

    resolver.Resolver.diagnose = diagnose


_register_ics55()
_log_resolver_errors()

if __name__ == '__main__':
    from klayout_pex.__main__ import main
    sys.argv[0] = 'kpex'
    args = sys.argv[1:]
    # the process stack has every permittivity x 0.9 (half node, see README): the background
    # permittivity of the field solvers (kpex default 3.9) is scaled the same way
    if any(a in ('--pdk=ics55',) for a in args) or \
            any(a == '--pdk' and b == ICS55_NAME for a, b in zip(args, args[1:])):
        if not any(a == '--k-void' or a.startswith('--k-void=') for a in args):
            sys.argv += ['--k-void', '3.6']
    main()
