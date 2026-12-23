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

# KLayout batch script (klayout -b -r cell_layer_area.py -rd gds="a.gds b.gds"
# -rd layers="2/1 41/1" -rd boundary=351/12 -rd output=areas.txt): merged area
# (um^2) of each layer per cell, clipped to the cell's placement boundary
# (boundary layer, else the cell bbox). Output lines "CELL LAYER AREA". Used by
# ICS55.FillInsertion for the density aware decap insertion.
import pya

gds_files = gds.split()  # noqa: F821 (set by -rd)
layer_specs = layers.split()  # noqa: F821
bl, bd = (int(x) for x in boundary.split("/"))  # noqa: F821

with open(output, "w") as out:  # noqa: F821
    for path in gds_files:
        ly = pya.Layout()
        ly.read(path)
        bidx = ly.find_layer(bl, bd)
        idx = {}
        for spec in layer_specs:
            l, d = (int(x) for x in spec.split("/"))
            idx[spec] = ly.find_layer(l, d)
        for c in ly.each_cell():
            box = pya.Box()
            if bidx is not None:
                box = pya.Region(c.begin_shapes_rec(bidx)).bbox()
            if box.empty():
                box = c.bbox()
            if box.empty():
                continue
            clip = pya.Region(box)
            for spec, li in idx.items():
                area = 0.0
                if li is not None:
                    r = pya.Region(c.begin_shapes_rec(li)).merged() & clip
                    area = r.area() * ly.dbu * ly.dbu
                out.write("%s %s %.6f\n" % (c.name, spec, area))
