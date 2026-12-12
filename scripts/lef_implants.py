#!/usr/bin/env python3
"""Removes the implant layer geometry from a standard cell LEF (in place or to a new file).
Usage: lef_implants.py <in.lef> <out.lef>

The vendor 9-track LEFs give the well bias pins VNW / VPW their shapes on the implant layers
(PP / NP, plus PVT / NVT). The pins stay, their PORT (and any OBS part) on those layers goes: no
wire ever connects there, and Magic cannot take it. Without the layers in its tech file LEF read
fails ("Don't know how to parse layer", fatal in LibreLane); with them it paints the shapes, each
one an unnamed node in the extraction (898081 errors and hours of run time on demo_antenna).

It also renames the pins of the Booth encoder cells BENC*: the vendor LEFs call them MET1 / MET2,
the liberty, Verilog and CDL M1 / M2 (a layer rename M1 -> MET1 that also hit the pin names), so
place and route could not connect them.
"""
import re
import sys

IMPLANTS = {"NP", "PP", "NVT1", "PVT1", "NVT3", "PVT3"}
# cell name pattern -> {pin name in the LEF: name in the other views}
PIN_RENAMES = {r"BENC\w+": {"MET1": "M1", "MET2": "M2"}}


def rename_pins(text):
    """(new text, number of pins renamed)"""
    out, names, pin, count = [], {}, None, 0
    for line in text.split("\n"):
        t = line.split()
        if t[:1] == ["MACRO"]:
            names = next((v for k, v in PIN_RENAMES.items() if re.fullmatch(k, t[1])), {})
        elif t[:1] == ["PIN"] and t[1] in names:
            pin = t[1]
            line = line.replace(pin, names[pin])
            count += 1
        elif pin and t == ["END", pin]:
            line = line.replace(pin, names[pin])
            pin = None
        out.append(line)
    return "\n".join(out), count


def strip(text):
    """(new text, number of LAYER sections removed)"""
    out, block, removed = [], None, 0
    skipping = False
    for line in text.split("\n"):
        t = line.split()
        if block is None:
            if t in (["PORT"], ["OBS"]):
                block, kept, skipping = [line], 0, False
            else:
                out.append(line)
            continue
        if t == ["END"]:
            if kept:
                out += block + [line]
            block = None
            continue
        if t[:1] == ["LAYER"]:
            skipping = t[1] in IMPLANTS
            removed += skipping
            kept += not skipping
        if not skipping:
            block.append(line)
    if block is not None:
        sys.exit("unterminated PORT / OBS block")
    return "\n".join(out), removed


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="latin-1") as f:
        text, n = strip(f.read())
    text, renamed = rename_pins(text)
    with open(sys.argv[2], "w", encoding="latin-1") as f:
        f.write(text)
    print("lef_implants: removed %d implant layer sections, renamed %d pins -> %s" % (n, renamed, sys.argv[2]))


if __name__ == "__main__":
    main()
