# ICS55 dummy fill (AA, PO, MET1-MET5, T4M2) for KLayout, density aware.
#
#   klayout -b -r ics55_fill.py -rd input=in.gds -rd output=out.gds [-rd topcell=TOP]
#           [-rd layers=AA,PO,M1,...] [-rd exclude_cells=REGEX] [-rd exclude_layers=...]
#           [-rd target=0.4 | target=AA:0.35,M3:0.5] [-rd max_margin=0.03] [-rd min_margin=0.02]
#           [-rd grad_margin=0.03] [-rd grad_chase=AA] [-rd aware=1] [-rd report_only=1] [-rd map=1]
#           [-rd density=1.0]
#
# This is LibreLane's KLAYOUT_FILLER_SCRIPT (KLayout.Filler passes input / output).
#
# Shapes and keep-outs. The dummy shapes, spacings and keep-outs are the AADUM_* / PODUM_* /
# MnDUM_* / T4M2DUM_* rules of the Calibre deck (pv/DRC/ICsprout_CalDRC_55LLULP1233_REV1_0_OS.drc)
# and the "Dummy rules" chapter (3.3.43) of the design rule manual:
#   - only three fixed shapes per layer, each with its own spacing to dummies and to
#     drawn shapes (e.g. METndm 2x2 / 0.8 / 10, 1x1 / 0.3 / 3, 0.22x0.89 / 0.25 / 0.3),
#   - keep-outs: dummy block (L;3), DMYBLK, METBLK, INDALL, LOGO, FUSEALL, NW1 edge, NW1res, CT,
#     the chip edge (inside CHIPBLK, the PR boundary on 351;12),
#   - METndm-R.1..3: the dummies of adjacent metal layers are shifted against each other,
#   - MnDUM_S_8 / T4MnDUM: 0.4 from 45 degree metal edges (seal ring corners, IO cells).
# Not covered: BMIM keep-out (no MIM in the flow).
# Every class is placed on one fixed grid (step = size + dummy spacing), which gives the
# dummy-to-dummy spacing by construction; the next class then fills what is left. Dummy PO
# keeps `dummy_cross` (0.1) to dummy AA and vice versa: no rule relates the two (AADUM_S_5 /
# PODUM_S_4 only see drawn PO / AA), they are just not overlapped.
# AA and PO lattices (2026-12-10, density closure step 5): PO 0.92 sits on a 1.6 um lattice
# (33 % at full fill); AA comes first with its 0.467 class on the 0.8 um grid of the same
# origin: 3 of its 4 sites lie in the 0.68 um channels between the PO sites (0.1065 um from the
# PO squares), the 4th on a PO site. The thinning uses the channel sites first and the PO sites
# only above a fill fraction of 3/4, so AA gets up to 25.6 % without taking any PO site. Bins
# where that is not enough for a window limit (`short`) switch to the AA 1x1 class on the PO
# sites (39 %, the former shared lattice). Before, AA 1x1 and PO 0.92 shared one lattice: in an
# empty area AA needs ~56 % of the sites for its 20 % (+ margin) window minimum, which left PO
# ~15 %: the cause of the PO_D_2_min windows on the bond pads, the 55 um core ring gap and the
# seal ring edge of demo_chip (final_fd: 218 failing windows, 105 with this lattice). The PO
# 0.381 class sits on the same 0.8 grid (spacing 0.419 >= PODUM_S_3 0.36).
#
# Density (aware=1, default). The script measures the density of every layer on the windows
# of the deck's density rules, from the drawn layout before and from the result after the fill:
#   AA   ACT_D_1 (100 / 50, 0.20 .. 0.80), ACT_D_3 (gradient 0.2 between neighbouring 100 um
#        windows, inside BULK = extent + 1), ACT_D_4 (whole chip 0.25 .. 0.75)
#   PO   PO_D_1 (whole chip 0.14 .. 0.40), PO_D_2 (100 / 50, 0.20 .. 0.65), PO_D_3 (gradient)
#   Mn   Mn_D_1 (100 / 50, 0.10 .. 0.80 inside extent - GRBLK - SRINGBLK - INDALL), Mn_D_3
#        (gradient inside extent - INDALL)
#   T4M2 T4M2_D_1 (100 / 50, 0.20 .. 0.85 inside extent - INDALL), T4M2_D_3 (gradient)
# (windows as the deck builds them: from the lower left of the bound, BACKUP at the top /
# right, gradient neighbours = the next window of the same row / column; the dummy block
# rules *_D_2 of AA / metal apply only next to L;3 blocks and are not modelled). Per layer, in
# the order of `layers`, every legal dummy is generated first (as before), then the layer is
# thinned per 10 um bin to a fill fraction x in [0, 1]: x starts at the per layer `target`
# density (TARGET below, `-rd target=` overrides) and is corrected window by window until no
# window exceeds max - max_margin, no window that can reach it is below min + min_margin and
# no two neighbouring gradient windows differ by more than gradient - grad_margin (the lower
# one is raised first, the higher one lowered if that is not enough; the max limit wins). A
# gradient pair that even full / no fill cannot repair (the drawn layout alone breaks it) is
# left at the target. PO does not chase its gradient rule at all when it has such a pair
# (raising PO takes the room AA needs and vice versa); AA chases every pair it can repair
# (`grad_chase`, default AA: the dense IO supply cells next to the IO / core edge windows,
# 2026-12-08: 22 -> 10 failing ACT_D_3 windows on demo_chip, PO_D_1 17.0 -> 16.4 %, PO_D_3
# unchanged; `-rd grad_chase=` restores the former policy). The kept dummies are picked by a low
# discrepancy dither (R2 sequence on the dummy grid index), so the fill stays uniform inside a
# bin. The DRM (3.3.43.1) wants the fill uniform over the whole chip, not only where a window
# fails: every bin gets the target, not just the failing windows. AA is processed first with a
# low target (it only needs its window minimum), PO then takes the rest of the free area (it
# is the scarce one: dummy PO is at most 33 %, none in the seal ring or between IO devices).
# aware=0 keeps every legal dummy (the former behaviour). The log lists per rule the worst
# window and the number of failing windows before (drawn only) and after the fill; map=1 adds
# the gradient window maps and the pairs the fill cannot repair.
#
# Standard cell rows: LibreLane puts filler cells on every free site and dummies cannot
# enter the rows (NW edge, AA / PO distances), so AA / PO density there has to come from
# the density filler cells of the library (FILL_CELLS). IO cells (exclude_cells, ics55io
# `^C4MIO_`): the fill never goes into their hierarchy, it is placed in the top cell. With the
# density control the IO cells are no longer kept out as a whole (`exclude_layers` empty by
# default; the former default kept AA..M5 out of them because full fill pushed M2-M5 over
# D_1_max): dummies go wherever the keep-outs allow it, also under the bond pads (top metal
# only) and in the free parts of the pad ring, and the per window limits keep the dense pad
# metal below D_1_max. `exclude_layers=AA,PO,...` restores the blanket keep-out (footprint +
# `exclude_halo`) for those layers.
#
# Ideas taken from the IHP SG13G2 open PDK filler (IHP-Open-PDK, ihp-sg13g2/libs.tech/klayout/
# tech/macros/sg13g2_filler_{ActGatP,Metal,TopMetal}.lym and tech/scripts/filler.py,
# Apache-2.0, (c) IHP PDK Authors), adapted, no code copied: the fill area is the whole die
# inside the edge keep-out with the keep-outs subtracted per layer instead of special casing
# cells; patterns from large to small, each filling what the previous left ("fill_with_left");
# Activ and GatPoly fill interleaved on matched patterns (here the AA / PO lattices); and
# a pattern density chosen between the min and max limits instead of maximum fill (IHP fixes
# it per pattern, here it is set per window from the measured density). The IHP scripts do
# not measure density; that part is our own.
#
# Fill cells are named <top>_FILL_<layer>_<class>, so a filled macro keeps its own fill
# cells when it is placed in a chip that is filled again; an earlier fill of the top cell
# itself is removed before filling (re-runs give the same result).

import math
import re
import time
import pya

opt = {
    "input": globals().get("input"),
    "output": globals().get("output"),
    "topcell": globals().get("topcell"),
    "layers": globals().get("layers", "AA,PO,M1,M2,M3,M4,M5,T4M2"),  # in this order
    "exclude_cells": globals().get("exclude_cells", r"^P65_1233_"),
    # layers kept out of the excluded cells (footprint + exclude_halo); empty: the density
    # control limits the fill there instead
    "exclude_layers": globals().get("exclude_layers", ""),
    "exclude_halo": float(globals().get("exclude_halo", "3.0")),
    "density": float(globals().get("density", "1.0")),
    # dummy AA <-> dummy PO clearance: no rule (AADUM_S_5 / PODUM_S_4 only see drawn PO / AA)
    "dummy_cross": float(globals().get("dummy_cross", "0.1")),
    "aware": globals().get("aware", "1") not in ("0", "false", "False", "no"),
    "target": globals().get("target", ""),
    "max_margin": float(globals().get("max_margin", "0.03")),
    "min_margin": float(globals().get("min_margin", "0.02")),
    "grad_margin": float(globals().get("grad_margin", "0.03")),
    "bin": float(globals().get("bin", "10")),
    "report_only": globals().get("report_only", "0") not in ("0", "false", "False", "no"),
    "map": globals().get("map", "0") not in ("0", "false", "False", "no"),
    # AA / PO: layers whose gradient rule is chased pair by pair even when some pairs cannot
    # be met by fill (the others skip the rule then)
    "grad_chase": [x.strip() for x in globals().get("grad_chase", "AA").split(",") if x.strip()],
}
if not opt["input"] or (not opt["output"] and not opt["report_only"]):
    raise RuntimeError("ics55_fill.py: -rd input=... -rd output=... are required")

# GDS layer numbers (DRM layer table / Calibre LAYER MAP)
NW1, NW1RES = (9, 1), (9, 4)
CT = (72, 1)
FUSEALL, EFUSEALL = (292, 12), (293, 12)
INDALL, LOGO = (302, 12), (355, 12)
CHIPBLK, DMYBLK, METBLK = (351, 12), (359, 12), (361, 12)
GRBLK, SRINGBLK = (354, 12), (354, 13)

# class: (w, h, dummy spacing, spacing to the drawn layer)
MET_CLASSES = [(2.0, 2.0, 0.8, 10.0), (1.0, 1.0, 0.3, 3.0), (0.22, 0.89, 0.25, 0.3)]
T4M_CLASSES = [(2.0, 2.0, 0.8, 10.0), (1.0, 1.0, 0.4, 0.6), (0.6, 1.2, 0.4, 0.6)]
# METndm-R.1..3 offsets between adjacent layers (per class, um)
MET_SHIFT = [0.2, 0.075, 0.07]

LAYERS = {
    # name: gds layer, classes, chip edge margin, keep-outs [(layer, distance)], extra
    # AA 0.467 on the 0.8 um grid (shift 0.2265: centred in the channels / on the sites of the
    # PO 0.92 lattice, see the header), AA 1x1 on the PO sites (only in the `short` bins, see
    # the fill loop), po_sites: the thinning of the 0.467 class prefers the channel sites
    "AA": dict(gds=2, classes=[(0.467, 0.467, 0.333, 1.6), (1.0, 1.0, 0.6, 1.6), (3.0, 3.0, 2.0, 1.6)],
               edge=0.6, block=2.0, dmyblk=2.0, shift=[0.2265, -0.04, 0.0], po_sites=True,
               keep=[((41, 1), 1.6), ((41, 2), opt["dummy_cross"]), (FUSEALL, 2.0), (EFUSEALL, 2.0), (NW1RES, 0.6), (LOGO, 0.1),
                     (INDALL, 2.0), (CT, 0.0)],
               nw_edge=0.3),
    # PO: the 0.92 class first (33 % on its grid, the 2.4 class only 23 % with its 2.6 spacing)
    "PO": dict(gds=41, classes=[(0.92, 0.92, 0.68, 0.8), (2.4, 2.4, 2.6, 0.8), (0.381, 0.381, 0.419, 0.8)],
               edge=0.6, block=2.0, dmyblk=2.0, shift=[0.0, 0.0, 0.2695],
               keep=[((2, 1), 0.8), ((2, 2), opt["dummy_cross"]), (NW1RES, 0.6), (LOGO, 0.1), (INDALL, 2.0), (CT, 0.0)],
               nw_edge=0.3),
}
for i, n in enumerate(["M1", "M2", "M3", "M4", "M5"]):
    LAYERS[n] = dict(gds=81 + i, classes=MET_CLASSES, edge=2.5, block=2.0, dmyblk=2.0,
                     keep=[(FUSEALL, 3.0), (LOGO, 0.1), (INDALL, 3.0), (METBLK, 0.0)],
                     wide=True, shift=[s * i for s in MET_SHIFT])
LAYERS["T4M2"] = dict(gds=103, classes=T4M_CLASSES, edge=2.5, block=2.0, dmyblk=2.0,
                      keep=[(FUSEALL, 3.0), (LOGO, 0.1), (INDALL, 3.0), (METBLK, 0.0)], wide=True,
                      shift=[0.6, 0.6, 0.6])

# Density rules of the deck per layer: (rule, kind, bound, min, max)
#   kind  win = WINDOW 100 STEP 50 BACKUP, grad = WINDOW 100 GRADIENT (min = limit), glob = chip
#   bound none = extent (DRC:1), bulk = extent + 1, chk = extent - INDALL,
#         reg1 = extent - GRBLK - SRINGBLK - INDALL
W, S = 100.0, 50.0
RULES = {
    "AA": [("ACT_D_1", "win", "none", 0.20, 0.80), ("ACT_D_3", "grad", "bulk", 0.20, None),
           ("ACT_D_4", "glob", "none", 0.25, 0.75)],
    "PO": [("PO_D_1", "glob", "none", 0.14, 0.40), ("PO_D_2", "win", "none", 0.20, 0.65),
           ("PO_D_3", "grad", "bulk", 0.20, None)],
    "T4M2": [("T4M2_D_1", "win", "chk", 0.20, 0.85), ("T4M2_D_3", "grad", "chk", 0.20, None)],
}
for i, n in enumerate(["M1", "M2", "M3", "M4", "M5"]):
    rn = "MET1" if i == 0 else n
    RULES[n] = [(rn + "_D_1", "win", "reg1", 0.10, 0.80), (rn + "_D_3", "grad", "chk", 0.20, None)]

# default targets: inside the window limits, high enough for the gradient against the dense
# pad ring metal (ics55io M3-M5 ~63 %) and below what full fill gives in an empty area. AA
# only gets what its window minimum (+ min_margin) and the chip minimum need: AA and PO
# dummies share the free area (one lattice), and PO is the scarce one (PO_D_1 >= 14 % over
# the chip, dummy PO at most 33 %, none in the seal ring and the IO devices)
TARGET = {"AA": 0.05, "PO": 0.30, "M1": 0.40, "M2": 0.45, "M3": 0.50, "M4": 0.50, "M5": 0.50,
          "T4M2": 0.50}
if opt["target"]:
    for item in opt["target"].split(","):
        item = item.strip()
        if not item:
            continue
        if ":" in item:
            k, v = item.split(":")
            TARGET[k.strip()] = float(v)
        else:
            for k in TARGET:
                TARGET[k] = float(item)

t_start = time.time()
ly = pya.Layout()
ly.read(opt["input"])
top = ly.cell(opt["topcell"]) if opt["topcell"] else ly.top_cell()
dbu = ly.dbu


def um(x):
    return int(round(x / dbu))


def region(ln_dt, cell=top):
    li = ly.find_layer(*ln_dt)
    if li is None:
        return pya.Region()
    r = pya.Region(cell.begin_shapes_rec(li))
    r.merge()
    return r


# Chip boundary: CHIPBLK (PR boundary) of the top cell, else its bounding box
chip = pya.Region()
li = ly.find_layer(*CHIPBLK)
if li is not None:
    chip = pya.Region(top.shapes(li))
if chip.is_empty():
    chip = pya.Region(top.bbox())
chip.merge()

# Areas of excluded cells (IO pads and pad ring by default); the fill is never put into
# their hierarchy, exclude_layers keeps those layers out of their footprint as well
excl = pya.Region()
if opt["exclude_cells"]:
    rx = re.compile(opt["exclude_cells"])

    def _walk(cell, t, depth):
        for inst in cell.each_inst():
            c = inst.cell
            if rx.search(c.name):
                excl.insert(inst.bbox().transformed(t))  # whole array if it is one
            elif depth < 3 and c.child_instances() > 0 and not inst.is_regular_array():
                _walk(c, t * inst.cplx_trans, depth + 1)

    _walk(top, pya.ICplxTrans(), 0)
    excl.merge()
excl_layers = [x.strip() for x in opt["exclude_layers"].split(",") if x.strip()]

# ---------------------------------------------------------------------------------------
# Density measurement (windows as the deck builds them, see svrf_runtime.rb sv_density)
# ---------------------------------------------------------------------------------------
ext = top.bbox()  # DRC:1 = EXTENT drawn original
ext_r = pya.Region(ext)
indall = region(INDALL)
grid = region(GRBLK) + region(SRINGBLK)
BOUNDS = {
    "none": ext_r,
    "bulk": pya.Region(ext.enlarged(um(1.0), um(1.0))),
    "chk": ext_r - indall,
    "reg1": ext_r - grid - indall,
}


def windows(bbox, win, step, backup=True):
    out = []
    w, s = um(win), um(step)
    x = bbox.left
    while True:
        x1, x2 = x, x + w
        if x2 > bbox.right:
            x1, x2 = (max(bbox.right - w, bbox.left), bbox.right) if backup else (x, bbox.right)
        y = bbox.bottom
        while True:
            y1, y2 = y, y + w
            if y2 > bbox.top:
                y1, y2 = (max(bbox.top - w, bbox.bottom), bbox.top) if backup else (y, bbox.top)
            out.append(pya.Box(x1, y1, x2, y2))
            if y + w >= bbox.top:
                break
            y += s
        if x + w >= bbox.right:
            break
        x += s
    return out


def neighbours(boxes):
    # the next window of the same row / column only (not diagonal, not an overlapping BACKUP)
    pairs = []
    idx = {}
    for i, b in enumerate(boxes):
        idx[(b.left, b.bottom, b.right, b.top)] = i
    for i, b in enumerate(boxes):
        j = idx.get((b.right, b.bottom, b.right + b.width(), b.top))
        if j is not None:
            pairs.append((i, j))
        j = idx.get((b.left, b.top, b.right, b.top + b.height()))
        if j is not None:
            pairs.append((i, j))
    return pairs


class AreaIndex:
    """merged flat region in a box tree, area queries per box"""

    def __init__(self, r):
        self.ly = pya.Layout()
        self.ly.dbu = dbu
        self.c = self.ly.create_cell("IDX")
        self.li = self.ly.layer()
        for p in r.each_merged():
            self.c.shapes(self.li).insert(p)

    def area(self, bx):
        loc = pya.Region()
        for sh in self.c.shapes(self.li).each_overlapping(bx):
            loc.insert(sh.polygon)
        return (loc & pya.Region(bx)).area()


def density_layer(name):
    g = LAYERS[name]["gds"]
    if name in ("AA", "PO"):
        r = region((g, 1)) + region((g, 2))
    else:
        r = (region((g, 1)) - region((g, 8))) + region((g, 2))
    r.merge()
    return r


class Measure:
    """window sets and window densities of one layer's rules"""

    def __init__(self, name):
        self.name = name
        self.rules = RULES[name]
        self.wins = {}
        self.bidx = {}
        for rule, kind, bound, lo, hi in self.rules:
            b = BOUNDS[bound]
            bb = b.bbox()
            if kind == "win":
                bx = windows(bb, W, S)
            elif kind == "grad":
                bx = windows(bb, W, W)
            else:
                bx = [bb]
            if bound not in self.bidx:
                self.bidx[bound] = AreaIndex(b)
            den = [self.bidx[bound].area(x) for x in bx]
            keep = [i for i, d in enumerate(den) if d > 0]
            bx = [bx[i] for i in keep]
            den = [den[i] for i in keep]
            self.wins[rule] = (kind, bound, lo, hi, bx, den, neighbours(bx) if kind == "grad" else [])

    def evaluate(self, layer_r):
        res = {}
        idx = {}
        for rule, (kind, bound, lo, hi, bx, den, nb) in self.wins.items():
            if bound not in idx:
                idx[bound] = AreaIndex(layer_r & BOUNDS[bound])
            d = [idx[bound].area(x) / a for x, a in zip(bx, den)]
            res[rule] = d
        return res

    def summary(self, res):
        out = []
        for rule, (kind, bound, lo, hi, bx, den, nb) in self.wins.items():
            d = res[rule]
            if kind == "grad":
                gr = [abs(d[i] - d[j]) for i, j in nb]
                bad = set()
                for (i, j), x in zip(nb, gr):
                    if x > lo:
                        bad.add(i)
                        bad.add(j)
                out.append((rule, "grad", max(gr) if gr else 0.0, len(bad), min(d), max(d)))
            else:
                nlo = sum(1 for x in d if lo is not None and x < lo)
                nhi = sum(1 for x in d if hi is not None and x > hi)
                out.append((rule, kind, min(d), max(d), nlo, nhi))
        return out


def fmt_map(name, tag, meas, res):
    # density of the gradient windows as a map (top row first), -rd map=1
    lines = []
    for rule, (kind, bound, lo, hi, bx, den, nb) in meas.wins.items():
        if kind != "grad":
            continue
        rows = {}
        for b, d in zip(bx, res[rule]):
            rows.setdefault(b.bottom, []).append((b.left, d))
        lines.append("%s %s %s (%%, 100 um windows, top row first)" % (name, tag, rule))
        for y in sorted(rows, reverse=True):
            lines.append("  " + " ".join("%3.0f" % (100 * d) for x, d in sorted(rows[y])))
    return lines


def fmt_summary(name, tag, summ):
    lines = []
    for s in summ:
        if s[1] == "grad":
            lines.append("%-5s %-6s %-9s range %5.1f .. %5.1f %%  max step %5.1f %%  windows failing %d"
                         % (name, tag, s[0], 100 * s[4], 100 * s[5], 100 * s[2], s[3]))
        else:
            lines.append("%-5s %-6s %-9s min %5.1f %%  max %5.1f %%  windows < min %d, > max %d"
                         % (name, tag, s[0], 100 * s[2], 100 * s[3], s[4], s[5]))
    return lines


# ---------------------------------------------------------------------------------------
# Bin model of the fill fraction
# ---------------------------------------------------------------------------------------
class Bins:
    def __init__(self, bbox, size):
        self.s = um(size)
        self.x0, self.y0 = bbox.left, bbox.bottom
        self.nx = max(1, int(math.ceil(bbox.width() / self.s)))
        self.ny = max(1, int(math.ceil(bbox.height() / self.s)))

    def box(self, i):
        ix, iy = i % self.nx, i // self.nx
        return pya.Box(self.x0 + ix * self.s, self.y0 + iy * self.s,
                       self.x0 + (ix + 1) * self.s, self.y0 + (iy + 1) * self.s)

    def of_point(self, x, y):
        ix = min(self.nx - 1, max(0, (x - self.x0) // self.s))
        iy = min(self.ny - 1, max(0, (y - self.y0) // self.s))
        return int(iy * self.nx + ix)

    def weights(self, bx):
        # (bin, overlap fraction of the bin) for the bins a window covers
        out = []
        ix1 = max(0, (bx.left - self.x0) // self.s)
        ix2 = min(self.nx - 1, (bx.right - 1 - self.x0) // self.s)
        iy1 = max(0, (bx.bottom - self.y0) // self.s)
        iy2 = min(self.ny - 1, (bx.top - 1 - self.y0) // self.s)
        a = float(self.s) * self.s
        for iy in range(int(iy1), int(iy2) + 1):
            for ix in range(int(ix1), int(ix2) + 1):
                b = self.box(iy * self.nx + ix) & bx
                if not b.empty() and b.area() > 0:
                    out.append((iy * self.nx + ix, b.area() / a))
        return out


def plan_fraction(name, meas, drawn_r, fill_area_bin, bins, xmax=None):
    """fill fraction per bin: target, then window corrections (max wins); xmax: upper limit
    of the fraction per bin (default 1)"""
    nb = bins.nx * bins.ny
    if xmax is None:
        xmax = [1.0] * nb
    tgt = TARGET.get(name, 0.4)
    # per bound: drawn and bound area per bin
    per = {}
    for bound in sorted(set(w[1] for w in meas.wins.values())):
        bi = AreaIndex(BOUNDS[bound])
        di = AreaIndex(drawn_r & BOUNDS[bound])
        a = [0.0] * nb
        n = [0.0] * nb
        for i in range(nb):
            bxx = bins.box(i)
            a[i] = bi.area(bxx)
            n[i] = di.area(bxx) if a[i] > 0 else 0.0
        per[bound] = (a, n)
    abin = float(bins.s) * bins.s
    # fill per bin and bound: fill area scaled by the bound share of the bin
    fb = {bound: [fill_area_bin[i] * (per[bound][0][i] / abin) for i in range(nb)] for bound in per}
    # the target refers to the bound of the layer's first rule (D_1: the window min / max)
    a0, n0 = per[meas.rules[0][2]]
    x = [0.0] * nb
    for i in range(nb):
        f = fill_area_bin[i]
        if f > 0:
            x[i] = min(xmax[i], max(0.0, (tgt * a0[i] - n0[i]) / f))
    # windows with their bin weights
    cons = []
    for rule, (kind, bound, lo, hi, bx, den, nbp) in meas.wins.items():
        ws = [bins.weights(b) for b in bx]
        cons.append((rule, kind, bound, lo, hi, ws, nbp))

    def dens(ws, bound):
        a, n = per[bound]
        f = fb[bound]
        num = sum(w * (n[i] + x[i] * f[i]) for i, w in ws)
        den = sum(w * a[i] for i, w in ws)
        return num / den if den > 0 else 0.0, den

    def dens_at(ws, bound, xv):
        # density with every bin of the window at fill fraction xv (0: drawn only, 1: full)
        a, n = per[bound]
        f = fb[bound]
        num = sum(w * (n[i] + xv * f[i]) for i, w in ws)
        den = sum(w * a[i] for i, w in ws)
        return num / den if den > 0 else 0.0

    def add(ws, bound, need):
        # raise the fill of a window by `need` area (dbu^2), spread over its spare fill
        f = fb[bound]
        spare = sum(w * max(0.0, xmax[i] - x[i]) * f[i] for i, w in ws)
        if spare <= 0 or need <= 0:
            return False
        k = min(1.0, need / spare)
        for i, w in ws:
            x[i] += max(0.0, xmax[i] - x[i]) * k
        return True

    def remove(ws, bound, need):
        f = fb[bound]
        have = sum(w * x[i] * f[i] for i, w in ws)
        if have <= 0 or need <= 0:
            return False
        k = min(1.0, need / have)
        for i, w in ws:
            x[i] -= x[i] * k
        return True

    # A gradient rule that the drawn layout breaks beyond repair in one pair of windows fails
    # anyway: for PO (AA and PO share the free area) it is then not chased at all, since
    # raising it takes the room AA needs for its own D_1 limits; AA (grad_chase) and the
    # metals still correct every repairable pair (the loop below skips the others)
    keep = []
    for c in cons:
        rule, kind, bound, lo, hi, ws, nbp = c
        if kind == "grad" and name in ("AA", "PO"):
            bad = [p for p in nbp
                   if abs(dens_at(ws[p[0]], bound, 0.0) - dens_at(ws[p[1]], bound, 1.0)) > lo
                   and dens_at(ws[p[0]], bound, 0.0) > dens_at(ws[p[1]], bound, 1.0)
                   or dens_at(ws[p[1]], bound, 0.0) - dens_at(ws[p[0]], bound, 1.0) > lo]
            if bad and name in opt["grad_chase"]:
                print("%s: %s cannot be met by fill in %d window pairs, the others are chased" % (name, rule, len(bad)))
            elif bad:
                print("%s: %s cannot be met by fill in %d window pairs, not chased" % (name, rule, len(bad)))
                continue
        keep.append(c)
    cons = keep
    mm, mn, gm = opt["max_margin"], opt["min_margin"], opt["grad_margin"]
    for it in range(60):
        x_old = list(x)
        for rule, kind, bound, lo, hi, ws, nbp in cons:
            if kind == "grad":
                g = lo - gm
                for i, j in nbp:
                    di, ai = dens(ws[i], bound)
                    dj, aj = dens(ws[j], bound)
                    if abs(di - dj) <= g:
                        continue
                    hi_w, lo_w, dh, dl, al, ah = (ws[i], ws[j], di, dj, aj, ai) if di > dj else (ws[j], ws[i], dj, di, ai, aj)
                    if dens_at(hi_w, bound, 0.0) - dens_at(lo_w, bound, 1.0) > lo:
                        continue  # cannot be met by fill (drawn layout): leave both at target
                    need = (dh - dl - g)
                    # raise the lower window (up to the target band), else lower the higher one
                    f = fb[bound]
                    spare = sum(w * max(0.0, xmax[k] - x[k]) * f[k] for k, w in lo_w)
                    up = min(need * al, spare)
                    if up > 0:
                        add(lo_w, bound, up)
                    rest = need - up / al
                    if rest > 1e-6:
                        remove(hi_w, bound, rest * ah)
        for rule, kind, bound, lo, hi, ws, nbp in cons:
            if kind == "grad":
                continue
            for w in ws:
                d, a = dens(w, bound)
                if lo is not None and d < lo + mn and dens_at(w, bound, 1.0) >= lo:
                    add(w, bound, (lo + mn - d) * a)
        for rule, kind, bound, lo, hi, ws, nbp in cons:
            if kind == "grad":
                continue
            for w in ws:
                d, a = dens(w, bound)
                if hi is not None and d > hi - mm:
                    remove(w, bound, (d - (hi - mm)) * a)
        ch = max(abs(p - q) for p, q in zip(x, x_old)) if nb else 0
        if ch < 1e-3:
            break
    if opt["map"]:
        # gradient pairs the plan leaves above the limit: density now / drawn only / full fill
        for rule, kind, bound, lo, hi, ws, nbp in cons:
            if kind != "grad":
                continue
            bx = meas.wins[rule][4]
            for i, j in nbp:
                di, dj = dens(ws[i], bound)[0], dens(ws[j], bound)[0]
                if abs(di - dj) > lo:
                    print("  %s pair %s / %s: %.0f / %.0f %% (drawn %.0f / %.0f, full %.0f / %.0f)" % (
                        rule, bx[i].to_dtype(dbu), bx[j].to_dtype(dbu), 100 * di, 100 * dj,
                        100 * dens_at(ws[i], bound, 0), 100 * dens_at(ws[j], bound, 0),
                        100 * dens_at(ws[i], bound, 1), 100 * dens_at(ws[j], bound, 1)))
    # bins at full fill in windows the plan leaves short (below min + min_margin / 2, or the
    # lower window of a gradient pair above the limit - grad_margin / 2)
    short = []
    for rule, kind, bound, lo, hi, ws, nbp in cons:
        if kind == "grad":
            for i, j in nbp:
                di, dj = dens(ws[i], bound)[0], dens(ws[j], bound)[0]
                if abs(di - dj) > lo - gm / 2:
                    short.append(ws[j] if di > dj else ws[i])
        elif lo is not None:
            for w in ws:
                if dens(w, bound)[0] < lo + mn / 2:
                    short.append(w)
    hot = set(k for w in short for k, f in w if x[k] >= 0.999 and f > 0)
    # bins at their xmax (< 1) in windows that fail a limit itself (not only its margin): the
    # caller lifts the cap there
    capped = set()
    for rule, kind, bound, lo, hi, ws, nbp in cons:
        if kind == "grad":
            for i, j in nbp:
                di, dj = dens(ws[i], bound)[0], dens(ws[j], bound)[0]
                if abs(di - dj) > lo:
                    capped |= set(k for k, f in (ws[j] if di > dj else ws[i])
                                  if xmax[k] < 1.0 and x[k] >= xmax[k] - 1e-3)
        elif lo is not None:
            for w in ws:
                if dens(w, bound)[0] < lo and dens_at(w, bound, 1.0) >= lo:
                    capped |= set(k for k, f in w if xmax[k] < 1.0 and x[k] >= xmax[k] - 1e-3)
    return x, hot, capped


# ---------------------------------------------------------------------------------------
# Fill
# ---------------------------------------------------------------------------------------
nw = region(NW1)
nw_edges = nw.edges()
dmyblk = region(DMYBLK)
report = []
dens_report = []


def wide_metal(r):
    # shapes with a width >= 1.5 (METndm-S.7: 0.6 from dummies)
    return r.sized(-um(0.75)).sized(um(0.75)) & r


R2A, R2B = 0.7548776662466927, 0.5698402909980532  # R2 low discrepancy sequence

LAYER_LIST = [x.strip() for x in opt["layers"].split(",") if x.strip()]
if not opt["report_only"]:
    # a fill of this top cell from an earlier run (LibreLane resumed from KLayout.Filler, a
    # second pass) is removed first, so the result is that of a fill of the unfilled layout;
    # fill cells of placed macros (<macro>_FILL_*) stay
    old_fill = set()
    for name in LAYER_LIST:
        pre = "%s_FILL_%s_" % (top.name, name)
        old_fill |= set(c.cell_index() for c in ly.each_cell() if c.name.startswith(pre))
    if old_fill:
        gone = [i for i in top.each_inst() if i.cell_index in old_fill]
        for i in gone:
            i.delete()
        for ci in old_fill:
            if ly.cell(ci).parent_cells() == 0:
                ly.delete_cell(ci)
        print("removed %d instances of an earlier fill of %s" % (len(gone), top.name))

for name in LAYER_LIST:
    L = LAYERS[name]
    g = L["gds"]
    meas = Measure(name) if name in RULES else None
    drawn_dens = density_layer(name)
    before = meas.evaluate(drawn_dens) if meas else None
    if meas:
        dens_report += fmt_summary(name, "before", meas.summary(before))
        if opt["map"]:
            dens_report += fmt_map(name, "before", meas, before)
    if opt["report_only"]:
        continue
    drawn = region((g, 1)) + region((g, 8))  # drawing + slot (slots belong to the metal)
    drawn.merge()
    placed = region((g, 2))  # existing dummies (filled macros, IP)
    base = chip.sized(-um(L["edge"]))
    if name in excl_layers:
        base -= excl.sized(um(opt["exclude_halo"]))
    base -= region((g, 3)).sized(um(L["block"]))
    base -= dmyblk.sized(um(L["dmyblk"]))
    for k, d in L["keep"]:
        base -= region(k).sized(um(d)) if d > 0 else region(k)
    if L.get("nw_edge"):
        base -= nw_edges.extended(um(L["nw_edge"]), um(L["nw_edge"]), um(L["nw_edge"]),
                                  um(L["nw_edge"]), True)  # 0.3 from the NW1 boundary, both sides
    wide = wide_metal(drawn) if L.get("wide") else pya.Region()
    if L.get("wide"):
        # MnDUM_S_8 / T4MnDUM: 0.4 from 45 degree metal (seal ring corners, IO cells)
        diag = drawn.edges().with_angle(pya.Edges.DiagonalEdges, False)
        if not diag.is_empty():
            # 0.4 + 10 nm: the extended box of a 45 degree edge has its corners rounded to the
            # grid, a dummy corner on it can be 0.5 nm too close (M1DUM_S_8 on demo_chip, 2026-12-10)
            d45 = um(0.41)
            base -= diag.extended(d45, d45, d45, d45, False)
    out_li = ly.layer(g, 2)
    placed0 = placed.dup()

    def gen_cands(order, only=None):
        # all legal dummies of the classes in `order` (indices into L["classes"]), in a holder
        # cell (then thinned into the top cell); only = {class: region} restricts a class
        pl = placed0.dup()
        holder = ly.create_cell("%s_FILLHOLD_%s" % (top.name, name))
        out = []  # per class: (class, fill cell, w, h, step_x, step_y, shift, [points])
        done = []
        for ci in order:
            w, h, sp, sd = L["classes"][ci]
            cw, chh = um(w), um(h)
            is_wide = min(w, h) >= 1.5
            allowed = base - drawn.sized(um(sd))
            if only and ci in only:
                allowed &= only[ci]
            if wide and not is_wide:
                allowed -= wide.sized(um(0.6))
            # to dummies already placed: the larger of the two spacings, 0.6 to wide dummies
            sp_prev = max([sp] + [L["classes"][k][2] for k in done] + ([0.6] if done and L.get("wide") else []))
            allowed -= pl.sized(um(sp_prev))
            allowed.merge()
            cname = "%s_FILL_%s_%s" % (top.name, name, ("%gx%g" % (w, h)).replace(".", "p"))
            fc = ly.cell(cname) or ly.create_cell(cname)
            fc.clear()
            fc.shapes(out_li).insert(pya.Box(0, 0, cw, chh))
            shift = um(L.get("shift", [0, 0, 0])[ci])
            step_x = um((w + sp) / opt["density"]) if opt["density"] < 1 else cw + um(sp)
            step_y = um((h + sp) / opt["density"]) if opt["density"] < 1 else chh + um(sp)
            pts = []
            if not allowed.is_empty():
                holder.clear_insts()
                holder.fill_region(allowed, fc.cell_index(), pya.Box(0, 0, cw, chh),
                                   pya.Vector(step_x, 0), pya.Vector(0, step_y),
                                   pya.Point(shift, shift), None, pya.Vector(0, 0), None, pya.Box())
                for inst in holder.each_inst():
                    if inst.cell_index != fc.cell_index():
                        continue
                    ca = inst.cell_inst
                    if ca.is_regular_array():
                        for ia in range(ca.na):
                            for ib in range(ca.nb):
                                d = ca.trans.disp + ca.a * ia + ca.b * ib
                                pts.append((d.x, d.y))
                    else:
                        d = ca.trans.disp
                        pts.append((d.x, d.y))
                for q in pts:
                    pl.insert(pya.Box(q[0], q[1], q[0] + cw, q[1] + chh))
            out.append((ci, fc, w, h, step_x, step_y, shift, pts))
            done.append(ci)
        holder.delete()
        return out

    def plan(cand, xmax=None):
        fab = [0.0] * nbin
        for ci, fc, w, h, sx, sy, shift, pts in cand:
            a = float(um(w)) * um(h)
            for px, py in pts:
                fab[bins.of_point(px + um(w) // 2, py + um(h) // 2)] += a
        return plan_fraction(name, meas, drawn_dens, fab, bins, xmax)

    bins = Bins(ext, opt["bin"])
    nbin = bins.nx * bins.ny
    cand = gen_cands(list(range(len(L["classes"]))))
    # fill fraction per bin
    if opt["aware"] and meas:
        # AA (po_sites): the fraction is capped at 3/4 = the channel sites of the 0.467 grid
        # (25.6 %), so AA leaves every PO site to PO, also where it only chases its margins
        # (min_margin / grad_margin) or a gradient against a dense neighbour; the cap is lifted
        # in the bins of windows that would fail a limit itself (2026-12-10: the core ring gap
        # of demo_chip took 30 % AA for the margins of the core windows next to it, its PO
        # windows fell to 19.9 %)
        xmax = [0.75 if L.get("po_sites") else 1.0] * nbin
        xb, hot, capped = plan(cand, xmax)
        for it in range(4):
            if not capped:
                break
            print("%s: cap lifted in %d bins" % (name, len(capped)))
            for k in capped:
                xmax[k] = 1.0
            xb, hot, capped = plan(cand, xmax)
        # AA: the 0.467 grid (34 % at full fill, PO keeps its lattice) is not enough in some
        # bins of windows that stay below a limit: those bins take the 1x1 lattice (39 %, on
        # the PO sites) instead, then the plan is redone (until no new bin is short)
        allhot = set()
        for it in range(4):
            if not (L.get("po_sites") and hot - allhot):
                break
            allhot |= hot
            hr = pya.Region()
            for k in allhot:
                hr.insert(bins.box(k))
                xmax[k] = 1.0
            hr.merge()
            print("%s: %d bins short of fill, 1x1 lattice there" % (name, len(allhot)))
            k1 = [k for k, c in enumerate(L["classes"]) if c[0] == 1.0][0]
            cand = gen_cands([k1] + [k for k in range(len(L["classes"])) if k != k1], {k1: hr})
            xb, hot, capped = plan(cand, xmax)
    else:
        xb = [1.0] * nbin

    n_total = 0
    for ci, fc, w, h, sx, sy, shift, pts in cand:
        n = 0
        off = 0.31 * ci
        for px, py in pts:
            xk = xb[bins.of_point(px + um(w) // 2, py + um(h) // 2)]
            if xk < 1.0:
                i, j = int(round((px - shift) / sx)), int(round((py - shift) / sy))
                if ci == 0 and L.get("po_sites"):  # the 0.467 class
                    # AA 0.467 grid: 3 of 4 sites lie in the channels of the PO 0.92 lattice,
                    # the 4th on a PO site; the channel sites are used first, the PO sites only
                    # for a fill fraction above 3/4 (where AA needs it), so PO keeps its sites
                    if i % 2 == 0 and j % 2 == 0:
                        xk = max(0.0, (xk - 0.75) * 4.0)
                        i, j = i // 2, j // 2
                    else:
                        xk = min(1.0, xk * 4.0 / 3.0)
                if (i * R2A + j * R2B + off) % 1.0 >= xk:
                    continue
            top.insert(pya.CellInstArray(fc.cell_index(), pya.Trans(pya.Vector(px, py))))
            n += 1
        if n == 0 and fc.parent_cells() == 0:
            # nothing fitted: drop the cell, else it is a second top cell (KLayout LVS
            # "multiple top cells")
            fc.delete()
        n_total += n
        report.append("%-5s %-10s %8d of %8d" % (name, "%gx%g" % (w, h), n, len(pts)))
    report.append("%-5s %-10s %8d" % (name, "total", n_total))
    if meas:
        after = meas.evaluate(density_layer(name))
        dens_report += fmt_summary(name, "after", meas.summary(after))
        if opt["map"]:
            dens_report += fmt_map(name, "after", meas, after)

print("\n".join(report))
print("Density per rule (windows of the deck; before = drawn layout, after = with fill)")
print("\n".join(dens_report))
print("ics55_fill.py: %.0f s" % (time.time() - t_start))
if not opt["report_only"]:
    ly.write(opt["output"])
