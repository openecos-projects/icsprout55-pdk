#!/usr/bin/env python3
"""Copy a GDS file into the layer numbering of the Magic tech file (ics55.tech).

Usage:
  magic_gds.py <in.gds> <out.gds>
  magic_gds.py --to-vendor <in.gds> <out.gds>

Magic only accepts GDS layer / datatype numbers up to 255. Every shape or text on a layer
above that (the icsprout55 marker layers CHIPBLK 351/12, NODRC 357/12, SUBCKTLVS 313/12,
PSUB 261/12, WELTXT 388/12, ...) is moved to (layer - 256, datatype + 100), which is where
ics55.tech reads it. Everything else is copied unchanged: the stream is rewritten record by
record (no layout database, any size, no dependencies).

--to-vendor goes the other way, for a GDS written by Magic: every datatype >= 100 (no PDK
layer has one) is moved back to (layer + 256, datatype - 100). Magic writes PSUB (native MOS)
and HRPBLK (high-R poly resistor) of the device generators (libs.tech/magic/ics55.tcl) there.
"""

import struct
import sys

LAYER, DATATYPE, TEXTTYPE, BOXTYPE = 0x0D, 0x0E, 0x16, 0x2E


def magic_ld(layer, datatype):
    if layer > 255 or datatype > 255:
        return (layer - 256 if layer > 255 else layer, datatype + 100)
    return (layer, datatype)


def vendor_ld(layer, datatype):
    if datatype >= 100:
        return (layer + 256, datatype - 100)
    return (layer, datatype)


def _records(f):
    while True:
        head = f.read(4)
        if len(head) < 4:
            return
        size, rtype, dtype = struct.unpack('>HBB', head)
        if size == 0:
            # zero padding after ENDLIB
            yield None, None, head + f.read()
            return
        if size < 4:
            raise ValueError('corrupt GDS record (size %d)' % size)
        yield rtype, dtype, head + f.read(size - 4)


def convert(src, dst, to_vendor=False):
    """Returns the number of renumbered (layer, datatype) pairs."""
    mapf = vendor_ld if to_vendor else magic_ld
    moved = set()
    with open(src, 'rb') as fi, open(dst, 'wb') as fo:
        layer_rec = None
        for rtype, dtype, rec in _records(fi):
            if rtype == LAYER:
                layer_rec = rec
                continue
            if layer_rec is not None:
                if rtype in (DATATYPE, TEXTTYPE, BOXTYPE):
                    l = struct.unpack('>h', layer_rec[4:6])[0]
                    d = struct.unpack('>h', rec[4:6])[0]
                    nl, nd = mapf(l, d)
                    if (nl, nd) != (l, d):
                        moved.add((l, d))
                        layer_rec = layer_rec[:4] + struct.pack('>h', nl)
                        rec = rec[:4] + struct.pack('>h', nd)
                fo.write(layer_rec)
                layer_rec = None
            fo.write(rec)
        if layer_rec is not None:
            fo.write(layer_rec)
    return len(moved)


def main():
    args = sys.argv[1:]
    to_vendor = bool(args) and args[0] == '--to-vendor'
    if to_vendor:
        args = args[1:]
    if len(args) != 2:
        sys.exit(__doc__)
    n = convert(args[0], args[1], to_vendor)
    print('magic_gds: %d layers renumbered -> %s' % (n, args[1]), file=sys.stderr)


if __name__ == '__main__':
    main()
