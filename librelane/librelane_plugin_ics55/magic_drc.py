# Copyright 2026 Ckristian Duran
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Magic DRC with every DRC style of ics55.tech, and the rule exemptions.

The raw result of scripts/ics55_drc_all.tcl (style, why, box per line) is filtered with
the exemption regions of the Calibre rules, which Magic cannot apply per rule
("<check> NOT INSIDE NODRC", "<check> NOT SRAMALL", ...): libs.tech/magic/
ics55_drc_waivers.json lists them per rule (per output "<rule>#<i>" where the outputs of a rule differ) as (mode, GDS
layers), mode

  inside    drop markers inside the region      (NOT INSIDE)
  interact  drop markers touching the region    (NOT INTERACT)
  not       drop markers inside the region      (NOT: the rest of a marker would stay; a
            Magic marker box is dropped only when it is covered)
  and       keep only markers touching the region (AND)

The regions are read from the GDS (all levels flattened). Magic's error boxes reach up to
the rule distance past Calibre's error region, so "inside" / "interact" use the region /
box grown by the largest distance of the rule ("halo" in the JSON): a violation within
that distance of an exemption region may be dropped, a marker is never kept where Calibre
drops it. Without a GDS (DEF / LEF run) nothing is filtered.

Usable alone:
  python3 magic_drc.py <raw.tsv> <waivers.json> [<gds> [<top cell>]] > filtered.tsv
"""

import json
import os
import re
import sys


def read_raw(path):
    out = []
    with open(path) as f:
        for line in f:
            line = line.rstrip("\n")
            if not line:
                continue
            st, why, c = line.split("\t")
            out.append((st, why, tuple(float(v) for v in c.split())))
    return out


def rule_of(why):
    return why.split(":")[0].strip()


def waiver_key(why):
    """outputs of one rule with different exemptions carry " {i}" at the end of the
    message; their waivers are listed as <rule>#<i>"""
    m = re.search(r" \{(\d+)\}$", why)
    return "%s#%s" % (rule_of(why), m.group(1)) if m else rule_of(why)


def apply_waivers(markers, waivers_json, gds=None, top=None):
    """markers: [(style, why, (x1, y1, x2, y2) um)] -> (kept, dropped count); top: the
    design cell (default: the only top cell, else the largest one)"""
    if not gds or not os.path.exists(gds):
        return markers, 0
    with open(waivers_json) as f:
        data = json.load(f)
    waivers = data.get("waivers", {})
    halos = data.get("halo", {})
    need = {waiver_key(m[1]) for m in markers} & set(waivers)
    if not need:
        return markers, 0
    import klayout.db as db

    ly = db.Layout()
    ly.read(gds)
    if top and ly.has_cell(top):
        top = ly.cell(top)
    else:
        # a filled GDS can carry unplaced cells as extra top cells
        top = max(ly.top_cells(), key=lambda c: c.bbox().area())
    cache = {}

    def region(layers):
        key = tuple(tuple(x) for x in layers)
        if key not in cache:
            r = db.Region()
            for l, d in layers:
                li = ly.find_layer(l, d)
                if li is not None:
                    r.insert(top.begin_shapes_rec(li))
            r.merge()
            cache[key] = r
        return cache[key]

    kept, dropped = [], 0
    for m in markers:
        ws = waivers.get(waiver_key(m[1]))
        if not ws:
            kept.append(m)
            continue
        x1, y1, x2, y2 = m[2]
        box = db.Region(db.Box(int(round(x1 / ly.dbu)), int(round(y1 / ly.dbu)),
                               int(round(x2 / ly.dbu)), int(round(y2 / ly.dbu))))
        halo = int(round(halos.get(rule_of(m[1]), 0) / ly.dbu))
        keep = True
        for mode, layers in ws:
            r = region(layers)
            if mode in ("inside", "not"):
                if (box - (r.sized(halo) if halo else r)).is_empty():
                    keep = False
            elif mode == "interact":
                if not (box.sized(halo) if halo else box).interacting(r).is_empty():
                    keep = False
            elif mode == "and":
                # restricted to the region: the box must overlap it
                if (box & r).is_empty():
                    keep = False
        if keep:
            kept.append(m)
        else:
            dropped += 1
    return kept, dropped


def write_librelane_report(markers, cell, path):
    """the report format of LibreLane's Magic.DRC (DRCObject.from_magic)"""
    byrule = {}
    for st, why, c in markers:
        byrule.setdefault(why, []).append(c)
    with open(path, "w") as f:
        f.write("%s\n" % cell)
        f.write("-" * 40 + "\n")
        for why, boxes in byrule.items():
            f.write("%s\n" % why)
            f.write("-" * 40 + "\n")
            for x1, y1, x2, y2 in boxes:
                f.write(" %.3fum %.3fum %.3fum %.3fum\n" % (x1, y1, x2, y2))
            f.write("-" * 40 + "\n")
        f.write("[INFO] COUNT: %d\n" % len(markers))


def main():
    raw, wj = sys.argv[1], sys.argv[2]
    gds = sys.argv[3] if len(sys.argv) > 3 else None
    top = sys.argv[4] if len(sys.argv) > 4 else None
    kept, dropped = apply_waivers(read_raw(raw), wj, gds, top)
    for st, why, c in kept:
        print("%s\t%s\t%s" % (st, why, " ".join("%.4f" % v for v in c)))
    print("exempted: %d" % dropped, file=sys.stderr)


if __name__ == "__main__":
    main()
