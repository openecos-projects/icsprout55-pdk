#!/usr/bin/env python3
"""Bond pad LEF of the vendor v2 IO (IC055L_PAD_1P6M_5IM_T4M2.lef) for OpenROAD place_bondpad.
Usage: pad_lef.py <in.lef> <out.lef>

The vendor macros are CLASS PAD with their shapes as obstructions and no pin. place_bondpad wants a
CLASS COVER macro with a pin on its top layer (PAD-0011 / PAD-0032). Every macro is made CLASS COVER
and the shapes on its top metal layer (T4M2, the RDL) become PIN pad (INOUT, SIGNAL). Nothing else
changes; the GDS is the vendor one.
"""
import re
import sys

TOP = "T4M2"


def fix(text):
    out = []
    for blk in re.split(r"(?=^MACRO )", text, flags=re.M):
        if not blk.startswith("MACRO "):
            out.append(blk)
            continue
        blk = re.sub(r"^(\s*)CLASS PAD ;", r"\1CLASS COVER ;", blk, count=1, flags=re.M)
        m = re.search(r"^  OBS\n(.*?)^  END\n", blk, flags=re.M | re.S)
        if m and not re.search(r"^  PIN ", blk, flags=re.M):
            rects, keep, layer = [], [], None
            for line in m.group(1).splitlines():
                s = line.strip()
                if s.startswith("LAYER "):
                    layer = s.split()[1]
                    keep.append([line])
                elif layer == TOP and s.startswith("RECT "):
                    rects.append(s)
                else:
                    if keep and not s.startswith("LAYER "):
                        keep[-1].append(line)
                    else:
                        keep.append([line])
            if rects:
                pin = "  PIN pad\n    DIRECTION INOUT ;\n    USE SIGNAL ;\n    PORT\n      LAYER %s ;\n%s\n    END\n  END pad\n" % (
                    TOP, "\n".join("        " + r for r in rects))
                obs = [seg for seg in keep if not (seg[0].strip().startswith("LAYER ") and seg[0].split()[1] == TOP)]
                obs = "".join("\n".join(seg) + "\n" for seg in obs)
                blk = blk[:m.start()] + pin + "  OBS\n" + obs + "  END\n" + blk[m.end():]
        out.append(blk)
    return "".join(out)


if __name__ == "__main__":
    open(sys.argv[2], "w").write(fix(open(sys.argv[1], encoding="latin-1").read()))
