"""ECC entry point for the seal ring (see ../README.md): runs tech/klayout/tech/ics55_sealring.py.

    sealring.py --input in.gds --output out.gds --die-width W --die-height H [--top-cell CELL]

ECC passes --top-cell; ics55_sealring.py takes the top cell of the input, so the cell must be that one.
"""
import os
import runpy
import sys


def _deck_dir():
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    for sub in (("tech", "klayout", "tech"), ("libs.tech", "klayout", "tech")):
        d = os.path.join(root, *sub)
        if os.path.isdir(d):
            return d
    sys.exit("ICS55 KLayout decks not found below %s" % root)


def main(argv):
    args, top = [], None
    it = iter(argv)
    for a in it:
        if a == "--top-cell":
            top = next(it)
        elif a.startswith("--top-cell="):
            top = a.split("=", 1)[1]
        else:
            args.append(a)
    if top and "--input" in args:
        try:
            import klayout.db as db
        except ImportError:
            import pya as db
        ly = db.Layout()
        ly.read(args[args.index("--input") + 1])
        tops = [c.name for c in ly.top_cells()]
        if tops != [top]:
            sys.exit("sealring.py: top cell %r requested, the input has top cells %s" % (top, tops))
    # ECC puts the IO ring 30 um inside the die and expects SRINGBLK clear of the IO corner cells: the 45 degree bend
    # of the default ring (--corner 67.7) cuts 647 um2 into each of them, a bend of 30 does not (SRCK / CHIPEDGE /
    # FRAME rules are clean with it, same die edge and layers). Give --corner to change it.
    if not any(a == "--corner" or a.startswith("--corner=") for a in args):
        args += ["--corner", "30"]
    script = os.path.join(_deck_dir(), "ics55_sealring.py")
    saved = sys.argv
    sys.argv = [script] + args
    try:
        runpy.run_path(script, run_name="__main__")
    finally:
        sys.argv = saved
    _rename_ring(args)


def _rename_ring(args):
    """ECC knows the ring cell as ics55_sealring (its schematic netlist ignores it): rename <top>_SEALRING."""
    try:
        import klayout.db as db
    except ImportError:
        import pya as db
    out = args[args.index("--output") + 1]
    ly = db.Layout()
    ly.read(out)
    ring = [c for c in ly.each_cell() if c.name.endswith("_SEALRING")]
    if len(ring) == 1 and ly.cell("ics55_sealring") is None:
        ring[0].name = "ics55_sealring"
        so = db.SaveLayoutOptions()
        so.write_context_info = False
        ly.write(out, so)


if __name__ == "__main__":
    main(sys.argv[1:])
