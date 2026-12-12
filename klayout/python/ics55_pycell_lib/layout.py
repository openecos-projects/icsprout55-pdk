"""Painter (draw.py) -> KLayout cell."""

try:
    import pya
except ImportError:  # standalone Python with the klayout package
    import klayout.db as pya

from .tech import LAYERS

# cut layers stay single boxes; every other layer is merged into polygons
_CUTS = {'CT', 'VIA1', 'VIA2', 'VIA3', 'VIA4', 'T4V2', 'RV'}


def insert(painter, layout, cell):
    """insert the drawing of painter into cell (layout dbu must be 0.001)"""
    scale = int(round(0.001 / layout.dbu))
    shapes, labels = painter.layers()
    for name, boxes in sorted(shapes.items()):
        li = layout.layer(*LAYERS[name])
        reg = pya.Region()
        for b in boxes:
            reg.insert(pya.Box(b[0] * scale, b[1] * scale, b[2] * scale, b[3] * scale))
        if name not in _CUTS:
            reg.merge()
        cell.shapes(li).insert(reg)
    for text, lay, x, y, _ in labels:
        li = layout.layer(*LAYERS[lay])
        t = pya.Text(text, pya.Trans(x * scale, y * scale))
        cell.shapes(li).insert(t)
