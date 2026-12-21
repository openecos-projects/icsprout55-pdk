#!/usr/bin/env python3
"""Reorders the structures of a GDSII file so that every cell comes before the cells that place it.
Usage: gds_order.py <in.gds> <out.gds>      (in and out may be the same file)

The IO GDS of ICS55 v2 places 1623 of its 2541 cells before it defines them. Magic then needs
over half an hour per step to read it (LibreLane loads PAD_GDS in every Magic step, also for
designs without pads); reordered, a few seconds. Only the order of the BGNSTR .. ENDSTR blocks
changes: each block is copied byte for byte, so no geometry can change. No dependencies.
"""
import struct
import sys

BGNSTR, STRNAME, ENDSTR, SNAME, ENDLIB = 0x05, 0x06, 0x07, 0x12, 0x04


def parse(data):
    """(library header, [(name, bytes, [referenced names])], library tail)"""
    pos, header_end, tail = 0, None, None
    cells = []
    start = name = None
    refs = []
    while pos + 4 <= len(data):
        length, rtype = struct.unpack_from(">HB", data, pos)
        if length < 4:
            break  # padding
        body = data[pos + 4:pos + length]
        if rtype == BGNSTR:
            if header_end is None:
                header_end = pos
            start, name, refs = pos, None, []
        elif rtype == STRNAME:
            name = body.rstrip(b"\0")
        elif rtype == SNAME:
            refs.append(body.rstrip(b"\0"))
        elif rtype == ENDSTR:
            cells.append((name, data[start:pos + length], refs))
            start = None
        elif rtype == ENDLIB:
            tail = data[pos:pos + length]
            break
        pos += length
    if header_end is None or tail is None or start is not None:
        sys.exit("not a complete GDSII file")
    return data[:header_end], cells, tail


def order(cells):
    """The cells with the placed ones first, otherwise in the order of the file."""
    by_name = {c[0]: c for c in cells}
    if len(by_name) != len(cells):
        sys.exit("a structure is defined twice")
    done, out = {}, []
    for root in by_name:
        stack = [(root, iter(by_name[root][2]))]
        if root in done:
            continue
        done[root] = False
        while stack:
            name, refs = stack[-1]
            for child in refs:
                if child not in by_name:
                    continue  # a reference to a cell of another file
                if child not in done:
                    done[child] = False
                    stack.append((child, iter(by_name[child][2])))
                    break
                if not done[child]:
                    sys.exit("recursive cell hierarchy at %s" % child.decode("latin-1"))
            else:
                stack.pop()
                done[name] = True
                out.append(by_name[name])
    return out


def forward_refs(cells):
    """Number of cells that are placed before their definition."""
    seen, early = set(), set()
    names = {c[0] for c in cells}
    for name, _, refs in cells:
        early.update(r for r in refs if r in names and r not in seen)
        seen.add(name)
    return len(early)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[1], "rb") as f:
        header, cells, tail = parse(f.read())
    new = order(cells)
    assert sorted(c[1] for c in new) == sorted(c[1] for c in cells) and forward_refs(new) == 0
    with open(sys.argv[2], "wb") as f:
        f.write(header + b"".join(c[1] for c in new) + tail)
    print("gds_order: %d cells, %d placed before their definition -> 0 (%s)"
          % (len(cells), forward_refs(cells), sys.argv[2]))


if __name__ == "__main__":
    main()
