"""Add an ICS55 seal ring around a die.

The ring follows the foundry's seal ring checks (SRCK_* in the Calibre deck).
Distances are measured inward from the die edge, which is the DRC window edge:

* every metal (M1-M5, T4M2): an outer ring 2 um wide, 2 um from the edge
  (SRCK_3, SRCK_5), and an inner ring 4 um wide, 2 um inside the outer one
  (SRCK_4, SRCK_6);
* CT and V1-V4 bars 0.09 um wide, T4V2 bars 0.36 um wide, all inside the inner
  ring, enclosed by metal on both sides by at least 0.375/0.5/0.44 um (SRCK_11,
  SRCK_14);
* an RDL ring 5.5 um wide, 4.5 um from the edge, on a 3 um RV slot 6.5 um
  from the edge (SRCK_7 to SRCK_10);
* a P+ active ring under the inner ring that the contact bars tie to the
  metal stack.

SRINGBLK (354/13) and the dummy-fill blockages cover the whole ring band.
"""

import argparse
import sys

try:
    import pya
except ImportError:
    import klayout.db as pya

BAND = 24.0  # SRINGBLK and fill-blockage width, um

OUTER_RING = (2.0, 4.0)
INNER_RING = (6.0, 10.0)
METALS = ((81, 1), (82, 1), (83, 1), (84, 1), (85, 1), (103, 1))

# (layer, datatype) -> bar centre lines (distance from the edge) and width.
BARS = {
    (72, 7): ((7.0, 9.0), 0.09),  # CT bar
    (91, 7): ((7.0, 9.0), 0.09),  # V1 bar
    (92, 7): ((7.0, 9.0), 0.09),  # V2 bar
    (93, 7): ((7.0, 9.0), 0.09),  # V3 bar
    (94, 7): ((7.0, 9.0), 0.09),  # V4 bar
    (113, 7): ((8.0,), 0.36),  # T4V2 bar
}

RINGS = {
    (2, 1): (6.5, 9.5),  # active, tied to the stack by the CT bars
    (53, 1): (6.2, 9.8),  # P+ implant over the active
    (123, 1): (4.5, 10.0),  # RDL
    (120, 1): (6.5, 9.5),  # RV slot
}

BLOCKAGES = ((2, 3), (41, 3), (81, 3), (82, 3), (83, 3), (84, 3), (85, 3), (103, 3))


def ring(dbu, w, h, t0, t1):
    """The band between t0 and t1 inside the die box (0, 0, w, h)."""

    def box(t):
        return pya.Box(round(t / dbu), round(t / dbu), round((w - t) / dbu), round((h - t) / dbu))

    return pya.Region(box(t0)) - pya.Region(box(t1))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--die-width", type=float, required=True)
    parser.add_argument("--die-height", type=float, required=True)
    parser.add_argument("--top-cell", default=None)
    args = parser.parse_args()

    ly = pya.Layout()
    ly.read(args.input)
    top = ly.cell(args.top_cell) if args.top_cell else ly.top_cell()
    if top is None:
        sys.exit(f"Top cell '{args.top_cell}' not found in {args.input}")
    w, h = args.die_width, args.die_height
    if min(w, h) <= 2 * BAND + 2.0:
        sys.exit(f"Die {w} x {h} um is too small for a {BAND} um seal ring band")

    dbu = ly.dbu
    sr = ly.create_cell("ics55_sealring")

    def put(layer, region):
        sr.shapes(ly.layer(*layer)).insert(region)

    put((354, 13), ring(dbu, w, h, 0.0, BAND))
    for layer in BLOCKAGES:
        put(layer, ring(dbu, w, h, 0.0, BAND))
    for layer in METALS:
        put(layer, ring(dbu, w, h, *OUTER_RING) + ring(dbu, w, h, *INNER_RING))
    for layer, (t0, t1) in RINGS.items():
        put(layer, ring(dbu, w, h, t0, t1))
    for layer, (centres, width) in BARS.items():
        for c in centres:
            put(layer, ring(dbu, w, h, c - width / 2, c + width / 2))

    top.insert(pya.CellInstArray(sr.cell_index(), pya.Trans()))
    opts = pya.SaveLayoutOptions()
    opts.write_context_info = False
    ly.write(args.output, opts)


if __name__ == "__main__":
    main()
