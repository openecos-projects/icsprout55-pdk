"""Semantics of the SVRF operation helpers (pv/klayout/tools/svrf/prelude.rb).

Each case builds a few shapes, applies one helper the way the generated decks
call it, and checks the count, area or edge length against what Calibre
reports for the same SVRF operation. All cases share one KLayout run.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

PDK_ROOT = Path(__file__).resolve().parent.parent
PRELUDE = PDK_ROOT / "pv/klayout/tools/svrf/prelude.rb"

L_SHAPE = [(0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2)]

# layer -> shapes: a box (x1, y1, x2, y2), a point list, or ("ring", outer, hole)
SHAPES: dict[int, list] = {
    10: [(0, 0, 1, 1), (1.1, 0, 2, 1)],  # 0.1 apart
    11: [(0, 0, 1, 1), (1.05, 1.05, 2, 2)],  # diagonal, 0.0707 apart
    12: [(0, 0, 1, 1), (1, 1, 2, 2)],  # corner to corner
    13: [(0, 0, 0.09, 1)],
    14: [(0.02, 0.1, 0.5, 0.5)],
    15: [(0, 0, 1, 1)],
    16: [(0.9, 0.2, 1.2, 0.4)],  # partly outside 15
    17: [(0, 0.2, 0.3, 0.4)],  # edge on 15's edge
    18: [(0, 0, 1, 1), (3, 0, 4, 1)],
    19: [(0.1, 0.1, 0.2, 0.2), (0.5, 0.5, 0.6, 0.6), (3.1, 0.1, 3.2, 0.2)],
    20: [(1, 0, 1.1, 1), (3, 0, 3.1, 1)],  # gates
    21: [(0, 0, 1, 1), (1.1, 0, 2, 1), (2, 0, 3, 1)],
    22: [(0, 0, 1, 1)],
    23: [(0.5, -1, 2, 2)],
    24: [(1, 0, 2, 1)],
    25: [[(0, 0), (1, 0), (1, 0.45), (2, 0.45), (2, 0.55), (1, 0.55), (1, 1), (0, 1)]],
    26: [(0, 0, 0.3, 0.5)],
    27: [(0, 0, 0.1, 0.3), (1, 0, 1.2, 0.2)],
    28: [("ring", (0, 0, 1, 1), (0.3, 0.3, 0.7, 0.7)), (0.45, 0.45, 0.55, 0.55),
         ("ring", (3, 0, 4, 1), (3.3, 0.3, 3.7, 0.7))],
    29: [L_SHAPE],
    30: [(0, 0, 1, 1)],
    31: [(0, 0, 0.1, 0.1), (1, 0, 1.1, 0.1)],
    32: [(-0.04, 0, 0.14, 0.1), (0.99, -0.01, 1.11, 0.11)],
    33: [(0, 0, 5, 10)],
    34: [(0, 0, 10, 10)],
    35: [(0, 0, 8, 10)],
    36: [(0, 0, 12, 10)],
    37: [(0, 0, 0.1, 1), (2, 0, 2.1, 1)],
    38: [(0.08, 1.44, 0.17, 1.53)],
    39: [(0.055, 1.0, 0.195, 1.54), (0.055, 1.54, 0.194, 1.555), (0.195, 1.43, 3.0, 1.54)],
    43: [(0, 0, 1, 1)],
    44: [(0, 1, 1, 2)],
    # nested rings, as in the seal ring: outer 0..20 (hole 2..18), inner 4..16 (hole 6..14)
    45: [("ring", (0, 0, 20, 20), (2, 2, 18, 18)), ("ring", (4, 4, 16, 16), (6, 6, 14, 14))],
    # nets: wells 40 joined by 41 contacts and 42 metal (upper pair) or not (lower)
    40: [(0, 0, 2, 2), (2.5, 0, 4.5, 2), (0, 5, 2, 7), (2.5, 5, 4.5, 7)],
    41: [(1, 1, 1.1, 1.1), (3.5, 1, 3.6, 1.1)],
    42: [(0.9, 0.9, 3.7, 1.2)],
    50: [(0, 0, 0.1, 0.1)],  # gate, 0.01 um2
    51: [(0, 0, 2, 0.1)],  # poly, 0.2 um2
    60: [(0, 0, 1, 1), (2, 0, 3, 1)],
    62: [[(0, 0), (2, 0), (0, 1.1547)], [(5, 0), (6, 0), (5, 1)]],
    63: [(0, 0, 1, 1)],
    64: [(0, 0, 1, 1), (3, 0, 4, 1)],
    65: [(1, 1, 2, 2), (4, 0, 5, 1)],
    68: [(0, 0, 0.149, 1), (1, 0, 1.15, 1), (2, 0, 2.151, 1)],  # around a 0.15 width
    69: [(0.015, 0.03, 0.105, 0.12)],  # touches 70 from above
    70: [(0, 0, 0.12, 0.03)],
    67: [(9.5, -0.5, 10.5, 1.5)],  # covers the left half of SUBCELL layer 66
    # two-layer checks
    71: [(0, 0, 2, 2)],
    72: [(0, 0, 2, 2), (2.3, 0, 4, 2)],  # 71 and a neighbour 0.3 away
    73: [(0.5, 0.5, 2, 1.5)],  # inside 72, on its right edge
    74: [(0.1, 0.1, 1, 1)],  # inside 71
    75: [(1.7, 0.5, 2, 1)],  # inside 71 on its right edge, 0.3 wide
    76: [(2, 0.5, 3, 1)],  # abuts 71 from outside
    # a comb in 78: the two teeth of 77 face each other through 77 itself
    77: [[(0, 0), (1, 0), (1, 1), (0.6, 1), (0.6, 0.95), (0.5, 0.95), (0.5, 1), (0, 1)]],
    78: [(0, 0, 1, 1), (0.5, 0.5, 1.5, 1)],  # overlapping as drawn
    79: [[(0, 0), (1, 0), (1, 1)]],
    # contacts: 80 has a 0.03 enclosure with the corner cut off in 81
    80: [(0, 0, 0.09, 0.09)],
    81: [[(-0.03, -0.03), (0.12, -0.03), (0.12, 0.1), (0.1, 0.1), (0.1, 0.12), (-0.03, 0.12)]],
    82: [("ring", (0, 0, 3, 3), (1, 1, 2, 2)), (1.4, 1.4, 1.6, 1.6)],  # island in the hole
    83: [(-5, -5, 5, 5)],
    84: [(0, 0, 6, 5)],
    85: [(0, 0, 12, 5)],
    86: [(-1, 0, 0.25, 2)],  # overlaps 71 by 0.25
    87: [(-1, 0, 0.35, 2)],  # by 0.35
    88: [(0.02, 0, 0.12, 10)],  # a line, seeded at its lower end by 89
    89: [(0.02, 0, 0.12, 0.1)],
    90: [(0, 0, 2, 2), (3, 0, 5, 2)],  # joined by via 92 only where 91 is
    91: [(3, 0, 5, 2)],
    92: [(1, 1, 1.1, 1.1), (1.2, 1, 1.3, 1.1), (4, 1, 4.1, 1.1), (4.2, 1, 4.3, 1.1)],
    93: [(0, 0, 0.1, 0.1)],
    94: [(0, 0, 1, 1), (0.5, 0, 1.5, 1)],  # 1.5 um2, drawn as 2 um2
    95: [(-1, 0.05, 0, 0.6)],  # abuts 71 on the left
    # metal ending on the line x + y = 0.25: 0.16 - y to the right of contact 80
    96: [[(-0.3, -0.3), (0.3, -0.3), (0.3, -0.05), (-0.05, 0.3), (-0.3, 0.3)]],
    97: [(0, 0, 1, 1), (1.5, 0, 2, 1)],
    98: [(1, 1, 1.5, 2)],  # meets both shapes of 97 at a corner
    99: [(0, 0, 12, 7), (0, 7, 7, 12)],  # 100 but its upper right corner
    100: [(0, 0, 12, 12)],
    101: [(0, 0, 1, 1), (1, 1, 2, 2)],  # meet at a corner
    102: [[(0, 0), (3, 0), (3, 2), (2, 3), (1, 3), (0, 2)]],
    103: [[(1, 0), (2, 0), (2, 1)]],  # meets the right edge of 15 at 45 degrees
    104: [[(0, 0), (2, 0), (2, 2), (1.4, 2), (1, 1), (0.6, 2), (0, 2)]],  # V notch
    # nets: 105 joined by 106 and 107, 108 on its own, all meeting at corners
    105: [(0, 0, 1, 1), (1, 1, 2, 2)],
    106: [(0.4, 0.4, 0.5, 0.5), (1.5, 1.5, 1.6, 1.6)],
    107: [(0.3, 0.3, 1.7, 1.7)],
    108: [(2, 2, 3, 3)],
    109: [(0.15, -0.1, 0.3, 1.1)],  # to the right of 13 and taller
    # 45 degree edge of 110 0.056 from the corner of 111; its lower end 0.1 from 112
    110: [[(0.24, 0.48), (0.48, 0.72), (0.9, 0.72), (0.9, 0.48)]],
    111: [(0.1, 0.64, 0.32, 0.9)],
    112: [(0, 0, 0.14, 0.6)],
}
TEXTS = {61: [("VDD_core", 0.5, 0.5)]}
# layer -> boxes drawn in a subcell placed at (10, 0)
SUBCELL: dict[int, list] = {66: [(0, 0, 1, 1)]}

EPS = 1e-9
# name -> (ruby expression giving a number, expected value, tolerance).
# hit() is 1 when a check reports anything: KLayout and Calibre may split one
# violation into a different number of edge pairs.
CASES: dict[str, tuple[str, float, float]] = {
    # EXT / INT / ENC: bounds, metric, SINGULAR, OUTSIDE ALSO, OVERLAP
    "ext_lt_0.2": ("hit(s_check(:ext, l(10), nil, nil, 0.2, {}))", 1, 0),
    "ext_lt_0.1_is_exclusive": ("hit(s_check(:ext, l(10), nil, nil, 0.1, {}))", 0, 0),
    "ext_le_0.1": ("hit(s_check(:ext, l(10), nil, nil, 0.101, {}))", 1, 0),
    "ext_lower_bound": ("hit(s_check(:ext, l(10), nil, 0.15, 0.2, {}))", 0, 0),
    "ext_diagonal_euclidean": ("hit(s_check(:ext, l(11), nil, nil, 0.1, {}))", 1, 0),
    "ext_diagonal_opposite": ("hit(s_check(:ext, l(11), nil, nil, 0.1, {metric: :projection}))", 0, 0),
    "ext_corner_singular": ("hit(s_check(:ext, l(12), nil, nil, 0.1, {singular: true, region: true}))", 1, 0),
    "ext_corner_not_singular": ("hit(s_check(:ext, l(12), nil, nil, 0.1, {region: true}))", 0, 0),
    "int_lt_0.1": ("hit(s_check(:int, l(13), nil, nil, 0.1, {}))", 1, 0),
    "enc_lt_0.03": ("hit(s_check(:enc, l(14), l(15), nil, 0.03, {}))", 1, 0),
    "enc_lt_0.01": ("hit(s_check(:enc, l(14), l(15), nil, 0.01, {}))", 0, 0),
    "enc_outside_also": ("s_check(:enc, l(16), l(15), nil, 0.01, {outside_also: true, region: true}).area", 0.04, 1e-6),
    "enc_overlap": ("hit(s_check(:enc, l(17), l(15), nil, 0.01, {overlap: true, region: true}))", 1, 0),
    "enc_no_overlap": ("hit(s_check(:enc, l(17), l(15), nil, 0.01, {region: true}))", 0, 0),
    # a inside b: the spacing to the other shapes of b still counts
    "ext_a_is_shape_of_b": ("hit(s_check(:ext, l(71), l(72), nil, 0.5, {region: true}))", 1, 0),
    "ext_a_on_edge_of_b": ("hit(s_check(:ext, l(73), l(72), nil, 0.5, {region: true}))", 1, 0),
    "ext_a_is_shape_of_b_far": ("hit(s_check(:ext, l(71), l(72), nil, 0.3, {region: true}))", 0, 0),
    "ext_b_inside_a": ("hit(s_check(:ext, l(71), l(74), nil, 0.5, {singular: true, region: true}))", 0, 0),
    "ext_abutting": ("hit(s_check(:ext, l(71), l(76), nil, 0.5, {singular: true, region: true, abut_0: true}))", 1, 0),
    "ext_abutting_not_singular": ("hit(s_check(:ext, l(71), l(76), nil, 0.5, {region: true, abut_0: true}))", 1, 0),
    "ext_abutting_edges": ("s_check(:ext, l(71), l(76), nil, 0.5, {bracket: :first, abut_0: true}).length", 0.5, 1e-6),
    "ext_abut_above_0": ("hit(s_check(:ext, l(71), l(76), nil, 0.5, {region: true}))", 0, 0),
    "ext_singular_abut_above_0": ("hit(s_check(:ext, l(71), l(76), nil, 0.5, {singular: true, region: true}))", 0, 0),
    "corner_touch_stays_two_shapes": ("s_area(l(101), nil, 1.5, false).count", 2, 0),
    "int_singular_corner_touch": ("hit(s_check(:int, l(101), nil, nil, 0.1, {singular: true, region: true, abut_0: true}))", 1, 0),
    "int_singular_ignores_notch": ("hit(s_check(:int, l(104), nil, nil, 0.1, {singular: true, region: true, abut_0: true}))", 0, 0),
    "ext_meet_at_45": ("hit(s_check(:ext, l(15), l(103), nil, 0.1, {region: true, abut: true}))", 1, 0),
    "ext_meet_at_45_no_abut": ("hit(s_check(:ext, l(15), l(103), nil, 0.1, {region: true}))", 0, 0),
    # ABUT > 0 < 90 reports edges that meet at 45 degrees also with a bound of > 0
    "ext_above_0_meet_at_45": ("hit(s_check(:ext, l(15), l(103), 0.001, 0.1, {region: true, singular: true, abut: true}))", 1, 0),
    "ext_above_0_abutting": ("hit(s_check(:ext, l(71), l(76), 0.001, 0.1, {region: true, singular: true, abut: true}))", 0, 0),
    # 109 lies outside 13, 0.15 from its far side
    "enc_a_outside_b": ("hit(s_check(:enc, l(109), l(13), nil, 0.2, {region: true, singular: true, abut: true, abut_0: true}))", 0, 0),
    # CORNER TO EDGE: a corner of the first layer to an edge of the second one
    "ext_corner_to_edge": ("hit(s_check(:ext, l(111), s_angle(l(110), 45.0, 45.000001, false), nil, 0.1, {region: true, corner_to_edge: true}))", 1, 0),
    "ext_edge_to_corner": ("hit(s_check(:ext, l(112), s_angle(l(110), 45.0, 45.000001, false), nil, 0.12, {region: true, corner_to_edge: true}))", 0, 0),
    "int_corner_touch": ("hit(s_check(:int, l(101), nil, nil, 0.1, {region: true, abut_0: true}))", 0, 0),
    # 33 lies in 34 with three sides on its boundary: enclosure 0 over 20 um
    "enc_flush": ("s_check(:enc, l(33), l(34), nil, 0.1, {bracket: :first, abut_0: true}).length", 20.0, 1e-6),
    "enc_flush_of_edges": ("s_check(:enc, l(33).edges, l(34), nil, 0.1, {bracket: :first, abut_0: true}).length", 20.0, 1e-6),
    "enc_flush_opposite": ("s_check(:enc, l(33), l(34), nil, 0.1, {metric: :projection, bracket: :first, abut_0: true})"
                           ".length", 20.0, 1e-6),
    "enc_flush_region": ("s_check(:enc, l(33), l(34), nil, 0.1, {region: true, abut_0: true}).merged.area",
                         0.004 * 20 - 2 * 0.004**2, 1e-6),
    "enc_flush_abut_above_0": ("hit(s_check(:enc, l(33), l(34), nil, 0.1, {region: true}))", 0, 0),
    "ext_edges_inside_polygon": ("hit(s_check(:ext, l(71), s_edges(l(74)), nil, 0.5, {region: true}))", 0, 0),
    "ext_inside_also": ("s_check(:ext, l(71), l(74), nil, 0.05, {region: true, inside_also: true}).merged.area",
                        0.014336, 1e-6),
    "int_edges_on_b_do_not_count": ("hit(s_check(:int, l(75), l(71), nil, 0.4, {region: true}))", 0, 0),
    "int_overlap": ("hit(s_check(:int, l(71), l(86), nil, 0.3, {region: true}))", 1, 0),
    "int_abutting_overlaps_by_0": ("s_check(:int, l(71), l(76), nil, 0.1, {region: true, abut_0: true}).area", 0.002, 1e-6),
    "int_abut_above_0": ("hit(s_check(:int, l(71), l(76), nil, 0.1, {region: true}))", 0, 0),
    "enc_edges_outside": ("hit(s_check(:enc, l(95).edges.with_angle(0), l(71), nil, 0.2, {region: true}))", 0, 0),
    "enc_opposite_45": ("s_check(:enc, l(80), l(96), nil, 0.1, {metric: :projection, bracket: :first}).length",
                        0.06, 0.003),
    # INT (a) b: the edges of a that violate nothing
    "int_negative_violation": ("(s_check(:int, s_edges(l(86)), l(71), nil, 0.301, {negative: true}) "
                               "& s_in_part(l(86).edges, l(71))).length", 0, 1e-6),
    "int_negative_good": ("(s_check(:int, s_edges(l(87)), l(71), nil, 0.301, {negative: true}) "
                          "& s_in_part(l(87).edges, l(71))).length", 2.0, 1e-6),
    "empty_operand_merges": ("s_not(l(78), l(999)).count + s_xor(l(78), l(999)).count", 2, 0),
    # selection
    "interact_point": ("s_interact(l(64), l(65), false).count", 1, 0),
    "not_interact_point": ("s_interact(l(64), l(65), true).count", 1, 0),
    "touch_point": ("s_touch(l(64), l(65), false).count", 1, 0),
    "interact_count_2": ("s_interact(l(18), l(19), false, 2, 3).count", 1, 0),
    "interact_any": ("s_interact(l(18), l(19), false).count", 2, 0),
    "not_interact_count_2": ("s_interact(l(18), l(19), true, 2, 3).count", 1, 0),
    "touch_count_2": ("s_touch(l(20), l(21), false, 2, 3).count", 1, 0),
    "touch_any": ("s_touch(l(20), l(21), false).count", 2, 0),
    "interact_singular": ("s_interact_singular(l(64), l(65)).count", 1, 0),
    # edges
    "inside_edge": ("s_edge_op(:inside, l(22), l(23), false).length", 2.0, 1e-6),
    "outside_edge": ("s_edge_op(:outside, l(22), l(23), false).length", 2.0, 1e-6),
    "coin_edge": ("s_edge_op(:coin, l(22), l(24), false).length", 1.0, 1e-6),
    "touch_edge": ("s_edge_op(:touch, l(22), l(24), false).length", 1.0, 1e-6),
    # coincident edges are neither inside nor outside
    "outside_edge_coincident": ("s_edge_op(:outside, l(22), l(24), false).length", 3.0, 1e-6),
    "inside_edge_coincident": ("s_edge_op(:inside, l(22), l(24), false).length", 0.0, 1e-6),
    # subcell edges against a top-level region (deep mode)
    "inside_edge_subcell": ("s_edge_op(:inside, l(66), l(67), false).length", 2.0, 1e-6),
    # widths 1 nm either side of the limit, and at it
    "width_lt_0.15": ("s_with_width(l(68), nil, 0.15, false).area", 0.149, 1e-6),
    "width_ge_0.15": ("s_with_width(l(68), 0.15, nil, false).area", 0.301, 1e-6),
    # a seed that only touches the region still grows into it
    "size_inside_touching": ("s_size(l(69), 25.0, nil, l(70), 0.02).area", 0.0036, 1e-6),
    "outside_edge_subcell": ("s_edge_op(:outside, l(66), l(67), false).length", 2.0, 1e-6),
    "meet_points_of_edges": ("s_meet(l(22).edges, 90.0).count", 4, 0),
    # boxes stacked at y=1: their vertical sides meet end to end at 180 degrees
    "holes_inner_nested": ("s_holes(l(45), true, false, nil, nil).area", 64.0, 1e-9),
    "holes_inner_keeps_island": ("s_holes(l(82), true, false, nil, nil).area", 1.0, 1e-9),
    "holes_inner_empty_island": ("s_holes(l(82), true, true, nil, nil).count", 0, 0),
    "holes_all_nested_merge": ("s_holes(l(45), false, false, nil, nil).area", 256.0, 1e-9),
    "inner_ring_by_touch": ("s_touch(l(45), s_holes(l(45), true, false, nil, nil), false, 1.0, 2.0).area", 80.0, 1e-9),
    "outer_ring_by_touch": ("s_touch(l(45), s_holes(l(45), false, false, nil, nil), false, 1.0, 2.0).area", 144.0, 1e-9),
    "meet2_collinear": ("s_meet2(l(43).edges.with_angle(90), l(44).edges.with_angle(90)).count", 0, 0),
    "meet2_right_angle": ("s_meet2(l(43).edges.with_angle(90), l(44).edges.with_angle(0)).count", 2, 0),
    # two 0.1 wide lines (layer 37): 4 line ends x 2 sides x 0.09 um near the end
    "intersecting_clipped": ("s_intersecting(s_convex_angle(l(37), 90.0, 90.000001, 90.0, 90.000001, nil, 0.11), "
                             "l(37), :second, 0.09).length", 0.72, 1e-6),
    # polygon measurements
    "with_width_lt_0.15": ("s_with_width(l(25), nil, 0.15, false).area", 0.1, 0.01),
    "with_width_ge_0.15": ("s_with_width(l(25), 0.15, nil, false).area", 1.0, 0.01),
    "enclose_rectangle_fits": ("s_enclose_rect(l(26), 0.2, 0.4, false).count", 1, 0),
    "enclose_rectangle_rotated": ("s_enclose_rect(l(26), 0.4, 0.2, false).count", 1, 0),
    "enclose_rectangle_too_big": ("s_enclose_rect(l(26), 0.4, 0.4, false).count", 0, 0),
    "rectangle_w_by_l": ("s_rectangle(l(27), 0.1, 0.101, 0.3, 0.301, nil, nil, false).count", 1, 0),
    "rectangle_square": ("s_rectangle(l(27), 0.2, 0.201, 0.2, 0.201, nil, nil, false).count", 1, 0),
    "holes": ("s_holes(l(28), false, false, nil, nil).count", 2, 0),
    "holes_inner": ("s_holes(l(28), true, false, nil, nil).count", 2, 0),
    "vertex_6": ("s_vertex(l(29), 6, 7, false).count", 1, 0),
    "size": ("s_size(l(30), 0.1, nil, nil, nil).area", 1.44, 1e-6),
    # 45 degree corners stay mitred: 0.5 + 0.1 * perimeter + 0.01 * (1 + 2 * 2.4142)
    "size_acute": ("s_size(l(79), 0.1, nil, nil, nil).area", 0.8997, 2e-3),
    # chords of 30 degrees: 1 + 4 * 0.1 + 3 * 0.01
    "size_bevel": ("s_size(l(30), 0.1, nil, nil, nil, 3).area", 1.43, 2e-4),
    # 2 steps of 0.05 and one of 0.025, not 3 of 0.05
    "size_inside_of_rest": ("s_size(l(30), 0.125, nil, l(83), 0.05).area", 1.5625, 1e-6),
    "size_inside_of_bevel": ("s_size(l(30), 0.1, nil, l(83), 0.1, 3).area", 1.43, 2e-4),
    "size_inside_of_long_line": ("s_size(l(89), 2.0, nil, l(88), 0.02).area", 0.21, 1e-6),
    "size_inside_of_whole_line": ("s_size(l(89), 11.0, nil, l(88), 0.02).area", 1.0, 1e-6),
    "size_underover_removes": ("s_size(l(30), 0.6, :underover, nil, nil).area", 0.0, 1e-9),
    "size_inside_of": ("s_size(l(30), 2.0, nil, l(34), 0.5).area", 9.0, 1e-9),
    "size_inside_of_saturates": ("s_size(l(30), 25.0, nil, l(34), 0.02).area", 100.0, 1e-9),
    # two seeds grown until they meet give one polygon, as Calibre's SIZE does
    "size_inside_of_merges": ("s_size(l(31), 1.0, nil, l(34), 0.1).count", 1, 0),
    # corners
    "convex_edge_2": ("s_convex_count(l(29), 2, 3).count", 4, 0),
    "convex_edge_1": ("s_convex_count(l(29), 1, 2).count", 2, 0),
    "convex_edge_0": ("s_convex_count(l(29), 0, 1).count", 0, 0),
    "convex_edge_angles_90": (f"s_convex_angle(l(29), 90.0, {90 + EPS}, 90.0, {90 + EPS}, nil, nil).count", 4, 0),
    "concave_corner_marks": ("s_meet(l(29), 270.0).count", 1, 0),
    "concave_mark_outside": ("(s_meet(l(29), 270.0) & l(29)).area", 0.0, 1e-12),
    "concave_mark_touches": ("s_touch(s_meet(l(29), 270.0), l(29), false).count", 1, 0),
    # a box holding the concave corner point touches the mark (PO_EX_2 L-bend)
    "box_touches_inner_mark": ("s_touch(l(34), s_meet(l(29), 270.0), false).count", 1, 0),
    "convex_mark_inside": ("(s_meet(l(29), 90.0) - l(29)).area", 0.0, 1e-12),
    "convex_corner_marks": ("s_meet(l(29), 90.0).count", 5, 0),
    # 102 has one 45 degree edge each way
    "angle_45_both_ways": ("s_angle(l(102), 45.0, 45.000001, false).count", 2, 0),
    "angle_not_45": ("s_angle(l(102), 45.0, 45.000001, true).count", 4, 0),
    "angle_range": ("s_angle(l(102), 44.9, 45.100001, false).count", 2, 0),
    "with_edge_at_corner": ("s_with_edge(l(97), l(98).edges, false).count", 0, 0),
    "with_edge_45": ("s_with_edge(l(96), l(96).edges.with_angle(-45), false).count", 1, 0),
    "with_edge_count_4": ("s_with_edge(l(63), s_convex_count(l(63), 2, 3), false, 4, 5).count", 1, 0),
    "with_edge_count_3": ("s_with_edge(l(63), s_convex_count(l(63), 2, 3), false, 3, 4).count", 0, 0),
    # RECTANGLE ENC
    "rectangle_enc": ("s_rect_enc(l(31), l(32), [[0, 0.04, 0], [0.03, 0.03, 0.03]], true).count", 1, 0),
    # 0.025 enclosure on all sides with a 1 nm notch of b at one corner
    "rectangle_enc_corner_notch": ("s_rect_enc(l(38), l(39), [[0.025, 0.025, 0.025]], true).count", 0, 0),
    "rectangle_enc_corner_cut": ("s_rect_enc(l(80), l(81), [[0.03, 0.03, 0.03]], true).count", 1, 0),
    "rectangle_enc_opposite_corner_cut": ("s_rect_enc(l(80), l(81), [[0.03, 0.03, 0]], true).count", 0, 0),
    # density
    "density_global_low": ("s_density(l(33), nil, 0.6, nil, nil, l(34), false).count", 1, 0),
    "density_global_ok": ("s_density(l(33), 0.6, nil, nil, nil, l(34), false).count", 0, 0),
    "density_windows_low": ("s_density(l(33), nil, 0.1, 5.0, nil, l(34), false).area", 50.0, 1e-6),
    # 12 um wide boundary, 5 um windows: BACKUP puts the last one at 7..12
    # (20% covered), without it the last one is 10..12, clipped (empty).
    "density_backup": ("s_density(l(35), nil, 0.3, 5.0, nil, l(36), true).area", 50.0, 1e-6),
    "density_clipped": ("s_density(l(35), nil, 0.3, 5.0, nil, l(36), false).area", 20.0, 1e-6),
    # a grid of one window: a boundary smaller than the window, and the backup corner
    "density_small_boundary": ("s_density(l(33), nil, 0.6, 20.0, nil, l(34), true).area", 100.0, 1e-6),
    "density_small_boundary_ok": ("s_density(l(33), nil, 0.4, 20.0, nil, l(34), true).count", 0, 0),
    "density_backup_corner": ("s_density(l(99), nil, 0.3, 5.0, nil, l(100), true).area", 25.0, 1e-6),
    "density_gradient": (f"s_density_gradient(l(33), 5.0, {0.2 + EPS}, nil, l(34)).area", 100.0, 1e-6),
    # windows at 0, 5 and 7 um with 100%, 20% and 0%: the last two overlap
    "density_gradient_backup": ("s_density_gradient(l(84), 5.0, 0.1, nil, l(85)).area", 50.0, 1e-6),
    # connectivity
    # vias 0.1 apart: the pair on one layer only is not connected, the other is
    "connect_by_needs_both_layers": ("s_check(:ext, s_netted(l(92), 'V', 1), nil, nil, 0.12, "
                                     "{region: true, net: :ne}).count", 1, 0),
    "net_not_connected": ("hit(s_check(:ext, s_netted(l(40), 'NW', 0), nil, nil, 1.0, {net: :ne}))", 1, 0),
    "net_connected": ("hit(s_check(:ext, s_netted(l(40), 'NW', 0), nil, nil, 1.0, {net: :eq}))", 1, 0),
    "singular_one_net": ("hit(s_check(:ext, s_netted(l(105), 'W', 2), nil, nil, 0.1, "
                         "{singular: true, region: true, net: :ne}))", 0, 0),
    "singular_two_nets": ("hit(s_check(:ext, s_netted(l(105), 'W', 2), s_netted(l(108), 'X', 2), nil, 0.1, "
                          "{singular: true, region: true, net: :ne}))", 1, 0),
    "net_area_ratio": (f"s_net_ratio(s_netted(l(40), 'NW', 0), [s_netted(l(42), 'M1', 0)], {EPS}, nil).count", 2, 0),
    "antenna_ratio_gt_10": (f"a_ratio(1, 'r1', ['PO', 'GATE'], {10 + EPS}, nil, nil, nil).count", 1, 0),
    "antenna_ratio_gt_30": (f"a_ratio(1, 'r2', ['PO', 'GATE'], {30 + EPS}, nil, nil, nil).count", 0, 0),
    "antenna_expression": (f"a_ratio(1, 'r3', ['PO', 'GATE'], {10 + EPS}, nil, nil, "
                           "lambda { |a, p| a['PO'] / a['GATE'] - 15 }).count", 0, 0),
    "antenna_accumulate": (f"a_ratio(1, 'r4', ['PO', 'GATE'], {30 + EPS}, nil, 'ACC', nil).count", 1, 0),
    "antenna_overlapping_shapes": (f"a_ratio(2, 'r5', ['WIRE', 'GATE2'], {150 + EPS}, nil, nil, nil).count", 0, 0),
    # text and drawn data
    "with_text": ("s_with_text(l(60), labels(61, 0), '*VDD*', false).count", 1, 0),
    "without_text": ("s_with_text(l(60), labels(61, 0), '*VSS*', false).count", 0, 0),
    "drawn_skew": ("s_drawn_skew([l(62)]).count", 1, 0),
}

SETUP = """
def l(n)
  input(n, 0)
end
def hit(layer)
  layer.count > 0 ? 1 : 0
end
defl("NW") { input(40, 0) }
defl("CT") { input(41, 0) }
defl("M1") { input(42, 0) }
defnet(0) do |n|
  n.connect(lay("NW"), lay("CT"))
  n.connect(lay("CT"), lay("M1"))
end
defl("GATE") { input(50, 0) }
defl("PO") { input(51, 0) }
defl("L0") { input(90, 0) }
defl("L1") { input(91, 0) }
defl("V") { input(92, 0) }
defnet(1) { |n| s_connect_by(n, lay("L0"), [lay("L1")], lay("V")) }
defl("W") { input(105, 0) }
defl("C2") { input(106, 0) }
defl("M2") { input(107, 0) }
defl("X") { input(108, 0) }
defnet(2) do |n|
  n.connect(lay("W"), lay("C2"))
  n.connect(lay("C2"), lay("M2"))
  n.connect(lay("X"), lay("C2"))
end
defl("GATE2") { input(93, 0) }
defl("WIRE") { input(94, 0) }
SVRF_STEPS = [lambda { |n| n.connect(lay("PO"), lay("GATE")) }, lambda { |n| n.connect(lay("WIRE"), lay("GATE2")) }]
defl("ACC") { a_ratio(1, "ACC", ["PO", "GATE"], 0.0, nil, nil, nil) }
"""


def _klayout() -> str:
    found = os.environ.get("KLAYOUT_BIN") or shutil.which("klayout")
    if not found:
        pytest.skip("klayout binary not found (set KLAYOUT_BIN or add klayout to PATH)")
    return found


def _write_gds(path: Path) -> None:
    db = pytest.importorskip("klayout.db")
    ly = db.Layout()
    ly.dbu = 0.001
    top = ly.create_cell("TOP")
    um = lambda v: round(v * 1000)  # noqa: E731
    for layer, shapes in SHAPES.items():
        sh = top.shapes(ly.layer(layer, 0))
        for s in shapes:
            if isinstance(s, tuple) and s[0] == "ring":
                poly = db.Polygon(db.Box(*map(um, s[1])))
                poly.insert_hole(db.Box(*map(um, s[2])))
                sh.insert(poly)
            elif isinstance(s, tuple):
                sh.insert(db.Box(*map(um, s)))
            else:
                sh.insert(db.Polygon([db.Point(um(x), um(y)) for x, y in s]))
    sub = ly.create_cell("SUB")
    for layer, boxes in SUBCELL.items():
        for b in boxes:
            sub.shapes(ly.layer(layer, 0)).insert(db.Box(*map(um, b)))
    top.insert(db.CellInstArray(sub.cell_index(), db.Trans(um(10), 0)))
    for layer, texts in TEXTS.items():
        for text, x, y in texts:
            top.shapes(ly.layer(layer, 0)).insert(db.Text(text, db.Trans(um(x), um(y))))
    ly.write(str(path))


@pytest.fixture(scope="module")
def results(tmp_path_factory: pytest.TempPathFactory) -> dict[str, float]:
    tmp = tmp_path_factory.mktemp("svrf_ops")
    gds = tmp / "ops.gds"
    _write_gds(gds)
    probes = "\n".join(f'puts "CASE {name} #{{({expr}).to_f}}" rescue puts "ERROR {name} #{{$!.message.lines.first}}"'
                       for name, (expr, _, _) in CASES.items())
    script = tmp / "ops.drc"
    script.write_text("\n".join(["source($input)", "deep", PRELUDE.read_text(), SETUP, probes, ""]))
    run = subprocess.run([_klayout(), "-b", "-r", str(script), "-rd", f"input={gds}"],
                         capture_output=True, text=True, check=False)
    assert run.returncode == 0, run.stdout + run.stderr
    print("\n".join(ln for ln in run.stdout.splitlines() if ln.startswith("ERROR")))
    return {m.group(1): float(m.group(2)) for m in re.finditer(r"^CASE (\S+) (\S+)$", run.stdout, re.M)}


@pytest.mark.parametrize("name", list(CASES))
def test_operation(results: dict[str, float], name: str) -> None:
    _, expected, tol = CASES[name]
    assert name in results, f"{name} did not run"
    assert abs(results[name] - expected) <= tol, f"{name}: got {results[name]}, want {expected}"


def test_shape_layers_are_unique() -> None:
    """A repeated SHAPES key would silently drop the earlier layer."""
    import ast

    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", None) == "SHAPES":
            keys = [k.value for k in node.value.keys]
            assert len(keys) == len(set(keys)), sorted(k for k in keys if keys.count(k) > 1)
            return
    raise AssertionError("SHAPES not found")
