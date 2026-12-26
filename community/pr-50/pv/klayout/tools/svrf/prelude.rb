# SVRF operation helpers for the generated ICS55 KLayout decks.
#
# tools/svrf2klayout.py emits calls to these helpers: each one implements one
# SVRF operation in the KLayout DRC DSL. Helpers dispatch on the operand type
# (polygons, edges or edge pairs) at run time. Bounds arrive as lo, hi with lo
# inclusive, hi exclusive and nil open; the generator converts SVRF
# constraints (<, <=, >, >=, ==) with a 1 dbu (or 1 dbu^2) epsilon.

SVRF_DBU = 0.001

# -- runtime: lazy derived layers, rule selection, connectivity ----------------
SVRF_DEFS = {}
SVRF_MEMO = {}

def defl(name, &blk)
  SVRF_DEFS[name] = blk
end

def lay(name)
  SVRF_MEMO.fetch(name) { SVRF_MEMO[name] = SVRF_DEFS.fetch(name).call }
end

SVRF_CONNECTS = {}
SVRF_NETTERS = {}
SVRF_NETS = {}

def defnet(comp, &blk)
  SVRF_CONNECTS[comp] = blk
end

def s_netter(comp)
  SVRF_NETTERS.fetch(comp) do
    n = netter
    SVRF_CONNECTS.fetch(comp).call(n)
    SVRF_NETTERS[comp] = n
  end
end

# Shapes of x, tagged with the net of the connected layer they derive from.
def s_netted(x, anchor, comp)
  nets = SVRF_NETS.fetch(anchor) { SVRF_NETS[anchor] = lay(anchor).nets(s_netter(comp)).merged }
  x.equal?(lay(anchor)) ? nets : nets.and(s_poly(x), props_copy)
end

# CONNECT l0 l1 .. BY v: a via shape joins l0 and lk only where it overlaps
# both. One on a single layer is a net of its own. The antenna deck repeats
# the statements for each step, so the joining parts are kept.
def s_connect_by(n, first, others, via)
  others.each do |o|
    key = [:via, first, o, via].map { |x| x.is_a?(Symbol) ? x : x.object_id }
    v = SVRF_MEMO.fetch(key) { SVRF_MEMO[key] = via & first & o }
    n.connect(first, v)
    n.connect(v, o)
    n.connect(v, via)
  end
end

def s_layer(region)
  DRC::DRCLayer.new(self, region)
end

def s_empty
  s_layer(RBA::Region.new)
end

def s_none?(x)
  x.data.is_empty?
end

def s_no_edges
  s_layer(RBA::Edges.new)
end

# An empty layer of the same kind as x.
def s_empty_like(x)
  x.edges? ? s_no_edges : s_empty
end

# x as a flat, merged region.
def s_flat(x)
  r = RBA::Region.new
  s_poly(x).data.each { |p| r.insert(p) }
  r.merged
end

# x as polygons. Calibre keeps polygons that touch at a single point apart.
def s_poly(x)
  return s_poly(x.polygons) if x.edge_pairs?
  return s_poly(x.extended(0, 0, SVRF_DBU, SVRF_DBU)) if x.edges?
  x.data.min_coherence = true unless x.data.min_coherence?
  x
end

# The edges of a polygon layer are kept with it: many rules ask for them again.
def s_edges(x)
  return x if x.edges?
  x.instance_variable_get(:@svrf_edges) || x.instance_variable_set(:@svrf_edges, x.edges)
end

# -- boolean -------------------------------------------------------------------
# Parts of edges e strictly inside, or strictly outside, region r: edges on
# r's boundary belong to neither. Edges#inside_part and #outside_part are not
# used: in deep mode they lose every edge of a subcell checked against a
# top-level region (KLayout 0.30.7).
def s_in_part(e, r)
  (e & r) - s_edges(r)
end

def s_out_part(e, r)
  e - r
end

# Boolean results are merged, also when one operand is empty: KLayout then
# hands the other operand through as drawn.
def s_and(a, b)
  return s_no_edges if (a.edges? || b.edges?) && (s_none?(a) || s_none?(b))
  return s_empty if s_none?(a) || s_none?(b)
  return s_edges(a) & s_edges(b) if a.edges? && b.edges?
  return s_in_part(a, s_poly(b)) if a.edges?
  return s_in_part(b, s_poly(a)) if b.edges?
  s_poly(a) & s_poly(b)
end

def s_or(a, b)
  return s_edges(a) + s_edges(b) if a.edges? && b.edges?
  s_poly(a) | s_poly(b)
end

def s_xor(a, b)
  return s_poly(s_none?(a) ? b : a).merged if s_none?(a) || s_none?(b)
  s_poly(a) ^ s_poly(b)
end

def s_not(a, b)
  return s_edges(a) - s_edges(b) if a.edges? && b.edges?
  return a if a.edges? && s_none?(b)
  return a - s_in_part(a, s_poly(b)) if a.edges?
  return s_poly(a).merged if s_none?(b)
  s_poly(a) - s_poly(b)
end

# -- selection by relation -----------------------------------------------------
def s_sel_input(a)
  a.edge_pairs? ? a.polygons : a
end

# Shapes of aa interacting with lo..hi-1 shapes of bb (any number when both
# are nil).
def s_counted(aa, bb, neg, lo, hi)
  args = []
  if lo || hi
    args << (lo || 1).to_i
    args << (hi - 1).to_i if hi
  end
  neg ? aa.not_interacting(bb, *args) : aa.interacting(bb, *args)
end

# INTERACT keeps whole shapes of a that touch or overlap b; a count range
# selects by the number of b shapes. Without a count, a contact in a single
# point is no interaction.
def s_interact(a, b, neg, lo = nil, hi = nil)
  aa = s_sel_input(a)
  bb = s_sel_input(b)
  unless lo || hi
    return neg ? aa : s_empty_like(aa) if s_none?(aa) || s_none?(bb)
    unless aa.edges? || bb.edges? || s_point_mark?(a) || s_point_mark?(b)
      sel = aa.interacting(bb)
      points = s_points_only(sel, bb)
      return neg ? aa.not_interacting(bb) : sel if s_none?(points)
      return neg ? aa.not_interacting(bb) + points : sel - points
    end
  end
  s_counted(aa, bb, neg, lo, hi)
end

# The shapes of sel, all of which interact with b, that meet it in points only.
def s_points_only(sel, b)
  c = sel.not_overlapping(b)
  return c if s_none?(c)
  c.not_interacting(c.edges & b.edges)
end

# INTERACT ... SINGULAR ONLY: shapes of a that meet b in single points only.
def s_interact_singular(a, b)
  pb = s_poly(b)
  s_points_only(s_poly(a).interacting(pb), pb)
end

def s_inside(a, b, neg)
  aa = s_sel_input(a)
  return neg ? aa : s_empty_like(aa) if s_none?(aa) || s_none?(b)
  neg ? aa.not_inside(s_poly(b)) : aa.inside(s_poly(b))
end

def s_outside(a, b, neg)
  aa = s_sel_input(a)
  return neg ? s_empty_like(aa) : aa if s_none?(aa) || s_none?(b)
  neg ? aa.not_outside(s_poly(b)) : aa.outside(s_poly(b))
end

def s_enclose(a, b, neg)
  return neg ? s_poly(a) : s_empty if s_none?(a) || s_none?(b)
  neg ? s_poly(a).not_covering(s_poly(b)) : s_poly(a).covering(s_poly(b))
end

# TOUCH: shapes of a that share boundary with b but do not overlap it; a
# count range selects by the number of b shapes touched.
# Corner and meet-point marks stand for Calibre's zero-area regions, which
# touch whatever contains them and overlap nothing.
def s_point_mark(x)
  x.instance_variable_set(:@svrf_point, true)
  x
end

def s_point_mark?(x)
  x.instance_variable_get(:@svrf_point) == true
end

def s_touch(a, b, neg, lo = nil, hi = nil)
  pa = s_poly(a)
  pb = s_poly(b)
  marks = s_point_mark?(a) || s_point_mark?(b)
  return neg ? pa : s_empty if !(lo || hi) && (s_none?(pa) || s_none?(pb))
  near = marks ? pa : pa.not_overlapping(pb)
  touching = s_counted(near, pb, false, lo, hi)
  touching -= s_points_only(touching, pb) unless marks || lo || hi
  neg ? pa - touching : touching
end

# CUT: shapes of a partly inside and partly outside b.
def s_cut(a, b, neg)
  pa = s_poly(a)
  pb = s_poly(b)
  cut = pa.overlapping(pb).not_inside(pb)
  neg ? pa - cut : cut
end

# -- edge operations -------------------------------------------------------------
# TOUCH EDGE keeps whole edges of a that share a segment with b's edges; the
# segment midpoints keep edges that only meet b at an end point out.
def s_edge_op(kind, a, b, neg)
  ea = s_edges(a)
  return (neg || kind == :outside) && !(neg && kind == :outside) ? ea : s_no_edges if s_none?(ea) || s_none?(b)
  pb = s_poly(b)
  eb = s_edges(b)
  res = case kind
    when :inside then s_in_part(ea, pb)
    when :outside then s_out_part(ea, pb)
    when :coin then ea & eb
    when :coin_inside then s_in_part(ea & eb, pb.sized(SVRF_DBU))
    when :coin_outside then (ea & eb) - s_in_part(ea & eb, pb.sized(SVRF_DBU))
    when :touch, :touch_outside then ea.interacting((ea & eb).centers(0, 0.0))
    when :touch_inside then ea.interacting((ea & eb).centers(0, 0.0)).interacting(pb)
    end
  neg ? ea - res : res
end

def s_edges_or(a, b)
  s_edges(a) + s_edges(b)
end

def s_edges_and(a, b)
  s_edges(a) & s_edges(b)
end

def s_edges_not(a, b)
  s_edges(a) - s_edges(b)
end

# WITH EDGE: polygons with (a count of) edges of e on their boundary. The
# shared parts, less 2 dbu at the ends and 1 dbu wide to either side, keep out
# edges that only meet the polygon at a corner.
def s_with_edge(a, e, neg, lo = nil, hi = nil)
  pa = s_poly(a)
  d = SVRF_DBU
  on = (s_edges(pa) & s_edges(e)).extended(-2 * d, -2 * d, d, d)
  sel = s_counted(pa, on, false, lo, hi)
  neg ? pa - sel : sel
end

def s_expand_edge(e, inside, outside, ext, joined)
  s_edges(e).extended(ext, ext, outside, inside, joined)
end

def s_length(e, lo, hi, neg)
  ee = s_edges(e)
  neg ? ee.without_length(lo, hi) : ee.with_length(lo, hi)
end

# ANGLE: edges by their angle to the x axis, 0 to 90 degrees to either side.
# KLayout finds nothing in the narrow range that stands for ==.
def s_angle(e, lo, hi, neg)
  ee = s_edges(e).data
  return s_layer(ee.with_abs_angle(lo, neg)) if lo && hi && hi - lo < 1e-5
  s_layer(ee.with_abs_angle(lo || 0.0, hi || 90.0, neg, true, hi.nil?))
end

# Corner marks at vertices with an interior angle in [lo, hi]: 2 dbu boxes, or
# dots (degenerate edges). KLayout measures a corner as interior angle - 180.
def s_corner_marks(a, lo, hi, as_edges = false)
  rng = (lo - 180.0)..(hi - 180.0)
  as_edges ? s_poly(a).corners(as_dots, rng) : s_poly(a).corners(as_boxes, rng)
end

# CONVEX EDGE x <count> [WITH LENGTH ..]: edges with lo..hi-1 convex end
# points.
def s_convex_count(a, lo, hi, llo = nil, lhi = nil)
  e = s_poly(a).edges
  dots = s_corner_marks(a, 0.0, 179.999, true)
  mn = (lo || 0).to_i
  mx = hi ? (hi - 1).to_i : 2
  res = nil
  (mn..[mx, 2].min).each do |n|
    part = n == 0 ? e.not_interacting(dots) : e.interacting(dots, n, n)
    res = res ? res + part : part
  end
  res ||= e - e
  (llo || lhi) ? res.with_length(llo, lhi) : res
end

# CONVEX EDGE x ANGLE1 .. ANGLE2 .. [WITH LENGTH ..]: edges whose two end
# points have interior angles in the given ranges.
def s_convex_angle(a, a1lo, a1hi, a2lo, a2hi, llo, lhi)
  e = s_poly(a).edges
  d1 = s_corner_marks(a, a1lo, a1hi, true)
  res = if a1lo == a2lo && a1hi == a2hi
    e.interacting(d1, 2, 2)
  else
    e.interacting(d1).interacting(s_corner_marks(a, a2lo, a2hi, true))
  end
  (llo || lhi) ? res.with_length(llo, lhi) : res
end

# ABUT == 90 between edges: points (2 dbu boxes) where an edge of a and an
# edge of b share an end point at a right angle. Collinear pieces of one side
# meet at 180 degrees and do not count. Edges are bucketed by direction; the
# decks' ANGLED rules confine drawn edges to multiples of 45 degrees.
def s_meet_points(a, b)
  d = SVRF_DBU
  ends = lambda { |e| (e.start_segments(0, 0) + e.end_segments(0, 0)).extended(d, d, d, d) }
  ea = s_edges(a)
  eb = s_edges(b)
  res = nil
  [[0, 90], [90, 0], [45, -45], [-45, 45]].each do |p, q|
    m = ends.call(ea.with_angle(p)) & ends.call(eb.with_angle(q))
    res = res ? res + m : m
  end
  s_point_mark(res.merged)
end

# INT/EXT x .. ABUT == 90 [INTERSECTING ONLY] REGION: marks where two edges
# of x meet. For polygons, the corners with the given interior angle, marked
# by a 1 dbu square on the measured side: outside a concave corner (EXT),
# inside a convex one (INT). Calibre's zero-size region there touches the
# polygon without overlapping it, and TOUCH selections rely on that.
def s_meet(a, interior)
  return s_meet_points(a, a) if a.edges?
  pa = s_poly(a)
  marks = s_corner_marks(pa, interior, interior)
  s_point_mark(interior >= 180.0 ? marks - pa : marks & pa)
end

def s_meet2(a, b)
  s_meet_points(a, b)
end

# INT/EXT .. < d ABUT INTERSECTING ONLY between two layers: the parts, within
# d of the other layer's edges, of the bracketed layer's edges that meet them
# at an end point.
def s_intersecting(a, b, which, d)
  ea = s_edges(a)
  eb = s_edges(b)
  mine, other = which == :second ? [eb, ea] : [ea, eb]
  s_in_part((mine - other).interacting(other), other.extended(d, d, d, d))
end

# -- polygon measurements -------------------------------------------------------
def s_area(a, lo, hi, neg)
  neg ? s_poly(a).without_area(lo, hi) : s_poly(a).with_area(lo, hi)
end

def s_perimeter(a, lo, hi, neg)
  neg ? s_poly(a).without_perimeter(lo, hi) : s_poly(a).with_perimeter(lo, hi)
end

# HOLES a [INNER | EMPTY]: INNER keeps the holes that contain no other hole
# (islands without a hole may lie inside), EMPTY those with nothing inside.
# Judged per hole; nested holes would merge into one polygon before the test.
def s_holes(a, inner, empty, lo, hi)
  pa = s_poly(a)
  h = pa.holes
  h = h.raw.not_covering(pa.with_holes(1, nil)).merged if inner && !empty
  h = h.raw.not_overlapping(pa).merged if empty
  (lo || hi) ? h.with_area(lo, hi) : h
end

def s_donut(a, lo, hi)
  mn = (lo || 1).to_i
  mx = hi ? (hi - 1).to_i : nil
  s_poly(a).with_holes(mn, mx)
end

def s_vertex(a, lo, hi, neg)
  keep = RBA::Region.new
  s_poly(a).data.each do |p|
    n = p.num_points
    ok = (lo.nil? || n >= lo) && (hi.nil? || n < hi)
    keep.insert(p) if ok != neg
  end
  s_layer(keep)
end

# WITH WIDTH: the parts of polygons whose width meets the bound. An opening by
# half of a lower bound keeps the wider parts; an upper bound removes them.
def s_with_width(a, lo, hi, neg)
  pa = s_poly(a)
  sel = pa
  sel = s_opened(pa, lo) & pa if lo && lo > 0
  sel -= s_opened(pa, hi) if hi
  sel = pa.interacting(sel) if lo && hi && (hi - lo) <= SVRF_DBU * 1.5
  neg ? pa - sel : sel
end

# The parts of a at least w wide. Shrinking by just under w / 2 takes half
# database units, so it runs at twice the scale.
def s_opened(a, w)
  d = (w / SVRF_DBU).round - 1
  up = RBA::ICplxTrans::new(2.0)
  r = a.data.transformed(up).sized(-d).sized(d).transformed(up.inverted)
  DRC::DRCLayer.new(self, r.merged)
end

# The labels of (layer, texttype) pairs, read once.
def s_labels(*pairs)
  SVRF_MEMO.fetch([:labels, pairs]) { SVRF_MEMO[[:labels, pairs]] = pairs.map { |l, t| labels(l, t) }.inject(:+) }
end

def s_with_text(a, texts, pattern, neg)
  return neg ? s_poly(a) : s_empty if s_none?(a) || s_none?(texts)
  t = texts.texts(pattern)
  neg ? s_poly(a).not_interacting(t) : s_poly(a).interacting(t)
end

# RECTANGLE: rectangles whose short side (w), long side (l) and aspect ratio
# meet the bounds.
def s_rectangle(a, wlo, whi, llo, lhi, alo, ahi, neg)
  pa = s_poly(a)
  rect = pa.rectangles
  rect = rect.with_bbox_min(wlo, whi) if wlo || whi
  rect = rect.with_bbox_max(llo, lhi) if llo || lhi
  rect = rect.with_bbox_aspect_ratio(alo, ahi) if alo || ahi
  neg ? pa - rect : rect
end

# ENCLOSE RECTANGLE: polygons able to hold a w x l rectangle, either way round.
def s_enclose_rect(a, w, l, neg)
  pa = s_poly(a)
  e = SVRF_DBU / 2.0
  fit = pa.sized(-(w / 2.0 - e), -(l / 2.0 - e)) | pa.sized(-(l / 2.0 - e), -(w / 2.0 - e))
  sel = pa.interacting(fit)
  neg ? pa - sel : sel
end

# RECTANGLE ENC a b GOOD s1 s2 s3 s4 ...: rectangles of a that meet none of the
# GOOD enclosure sets, given as [x, y, corner]: s1/s3 and s2/s4 are opposite
# sides, either way round. A side with OPPOSITE is measured straight out, one
# without in any direction, so b must also keep the corner distance there.
def s_rect_enc(a, b, goods, outside_also)
  pa = s_poly(a).rectangles
  pb = s_poly(b)
  return outside_also ? pa : s_empty if s_none?(pa) || s_none?(pb)
  bad = outside_also ? pa : pa.interacting(pb)
  goods.each do |dx, dy, corner|
    [[dx, dy], [dy, dx]].uniq.each do |x, y|
      next if s_none?(bad)
      sel = bad.interacting(bad.sized(x, 0).inside(pb))
      sel = sel.interacting(sel.sized(0, y).inside(pb))
      sel = sel.not_interacting(sel.enclosed(pb, corner).first_edges) if corner > 0
      bad -= sel
    end
  end
  bad
end

# SIZE a BY d [BEVEL n] [INSIDE OF w [STEP s]] [UNDEROVER | OVERUNDER]. Acute
# corners stay mitred up to 1 / sin(22.5) = 2.6 d, which is KLayout's
# acute_limit. INSIDE OF grows in floor(d / s) steps of s and one of the rest,
# each clipped to w.
def s_size(a, d, mode, within, step, bevel = nil)
  pa = s_poly(a)
  return s_empty if s_none?(pa)
  return s_size_inside(pa, d, s_poly(within), step || d, bevel) if within
  case mode
    when :underover then pa.sized(-d, acute_limit).sized(d, acute_limit)
    when :overunder then pa.sized(d, acute_limit).sized(-d, acute_limit)
    else bevel && d > 0 ? s_layer(s_bevel_sized(s_flat(pa), (d / SVRF_DBU).round, bevel)) : pa.sized(d, acute_limit)
  end
end

def s_size_inside(pa, d, w, step, bevel)
  raise "SIZE INSIDE OF with a negative size is not supported" if d < 0
  return s_empty if s_none?(w)
  total = (d / SVRF_DBU).round
  st = [(step / SVRF_DBU).round, total].min
  # A shape reaches every point of a polygon whose half perimeter is at most
  # d, so growing step by step is needed in larger polygons only. A bevelled
  # step reaches cos(45 / n) of its length.
  reach = bevel ? Math.cos(Math::PI / 4 / bevel) : 1.0
  small = w.with_perimeter(nil, 2.0 * d * reach)
  large = w - small
  res = small.interacting(pa.sized(st * SVRF_DBU, acute_limit) & small)
  seeds = pa.interacting(large.sized(st * SVRF_DBU))
  return res if s_none?(large) || s_none?(seeds)
  steps = [st] * (total / st)
  steps << total % st if total % st > 0
  if bevel
    lim = s_flat(large)
    cur = s_flat(seeds)
    steps.each { |t| cur = s_bevel_sized(cur, t, bevel) & lim }
  else
    # The first step is taken here: sized_inside clips its input to w, which
    # would drop a shape that only touches w.
    cur = (seeds.sized(st * SVRF_DBU, acute_limit) & large).data
    n = total / st - 1
    cur = cur.sized_inside(large.data, n * st, n, 3) if n > 0
    cur = cur.sized(total % st, 3) & large.data if total % st > 0
  end
  grown = s_layer(cur.merged)
  s_none?(res) ? grown : res | grown
end

# Region r (flat) grown by d dbu, with the convex 90 degree corners cut into n
# chords on the circle of radius d around the corner.
def s_bevel_sized(r, d, n)
  grown = r.sized(d, 3)
  dots = r.corners(-90.0, -90.0, 1)
  return grown if dots.is_empty?
  dirs = {}
  round = (0...(4 * n)).map { |i| Math::PI / 2 * i / n }
  disc = RBA::Polygon.new(round.map { |t| RBA::Point.new((d * Math.cos(t)).round, (d * Math.sin(t)).round) })
  cuts = RBA::Region.new
  discs = RBA::Region.new
  r.each do |p|
    s_convex_90(p) do |c, u, v|
      key = [u.x.round(4), u.y.round(4), v.x.round(4), v.y.round(4)]
      cut = dirs[key] ||= s_bevel_cut(u, v, d, n)
      cuts.insert(cut.moved(c.x, c.y))
      discs.insert(disc.moved(c.x, c.y))
    end
  end
  # What another edge or corner grows over stays.
  cover = (discs + r.edges.extended(0, 0, d, 0, false)).merged.sized(1).sized(-1)
  grown - (cuts.merged - cover)
end

# Yields the convex 90 degree corners of p with the outward unit normals of the
# two edges that meet there. Contours run clockwise, holes the other way round.
def s_convex_90(p)
  contours = [p.each_point_hull.to_a] + (0...p.holes).map { |h| p.each_point_hole(h).to_a }
  contours.each do |pts|
    pts.each_index do |i|
      c = pts[i]
      a = c - pts[i - 1]
      b = pts[(i + 1) % pts.size] - c
      next unless a.sprod(b) == 0 && a.vprod(b) < 0
      la = a.length
      lb = b.length
      yield c, RBA::DVector.new(-a.y / la, a.x / la), RBA::DVector.new(-b.y / lb, b.x / lb)
    end
  end
end

# The part of the square corner spanned by d * u and d * v beyond n chords.
def s_bevel_cut(u, v, d, n)
  at = lambda { |x, y| RBA::Point.new((d * (x * u.x + y * v.x)).round, (d * (x * u.y + y * v.y)).round) }
  arc = (0..n).map { |i| at.call(Math.cos(Math::PI / 2 * i / n), Math.sin(Math::PI / 2 * i / n)) }
  RBA::Polygon.new([at.call(1, 1)] + arc)
end

# -- dimensional checks -----------------------------------------------------------
# kind :int, :ext or :enc. o carries: metric (:projection, :square), angle
# (ABUT < angle), singular, region, measure_all, notch, bracket (:first or
# :second edges out), outside_also, inside_also, overlap, para, ortho_only,
# net (:eq or :ne, operands already netted), corner_to_edge, abut (edges
# that meet at an angle are a pair), abut_0 (so are coincident edges).
#
# Of two layers Calibre measures, for INT, the edges of each layer inside the
# other one, for EXT, those not inside it and, for ENC, the edges of a inside b
# or on its boundary.
def s_check(kind, a, b, lo, hi, o)
  return s_check_empty(kind, a, b, o) if s_none?(a) || (b && s_none?(b))
  edges_in = a.edges? || (b && b.edges?)
  mixed = b && a.edges? != b.edges?
  if mixed && kind == :enc
    a = a & s_poly(b) if a.edges?
  elsif mixed
    part = kind == :int ? :s_in_part : :s_out_part_or_on
    a.edges? ? a = send(part, a, s_poly(b)) : b = send(part, b, s_poly(a))
  end
  pa = edges_in ? s_edges(a) : s_poly(a)
  pb = b && (edges_in ? s_edges(b) : s_poly(b))
  lim = hi || (lo ? lo + 1.0 : 0.0)
  args = [lim]
  args << projection if o[:metric] == :projection
  args << square if o[:metric] == :square
  args << angle_limit(o[:angle]) if o[:angle]
  args << transparent if o[:measure_all]
  args << props_eq if o[:net] == :eq
  args << props_ne if o[:net] == :ne
  run = lambda do |x, y, more|
    case kind
      when :int then y ? x.overlap(y, *args, *more) : x.width(*args, *more)
      when :ext then y ? x.separation(y, *args, *more) : (o[:notch] ? x.notch(*args, *more) : x.space(*args, *more))
      when :enc then x.enclosed(y, *args, *more)
      end
  end
  # KLayout measures no spacing for a shape inside the other layer, so the
  # shapes of a that overlap b are measured by their edges.
  over = pb && kind == :ext && !edges_in && !o[:net] ? pa.overlapping(pb) : nil
  if over && !s_none?(over)
    ep = run.call(pa.not_overlapping(pb), pb, [])
    ep += s_clear_pairs(s_out_part_or_on(over.edges, pb).separation(s_out_part_or_on(pb.edges, over), *(args - [transparent])),
                        [over, pb])
  else
    ep = run.call(pa, pb, [])
  end
  if pb && kind == :int && !edges_in && !s_none?(ep)
    inner = s_in_part(pa.edges, pb).overlap(s_in_part(pb.edges, pa), *(args - [transparent]))
    ep = inner.interacting(ep.polygons)
  end
  # KLayout also measures ENC from the edges of a outside b, past the near side of b.
  if pb && kind == :enc && !edges_in && !o[:net] && !s_none?(ep)
    out = pa.interacting(ep.polygons(SVRF_DBU)).not_inside(pb)
    unless s_none?(out)
      ep = run.call(pa - out, pb, [])
      ep += ((out & pb).edges & out.edges).enclosed(pb.edges, *(args - [transparent]))
    end
  end
  ep = s_clear_pairs(ep, [mixed && b.edges? ? a : b]) if mixed && kind == :ext && o[:region] && o[:metric].nil?
  # SINGULAR: shapes that touch at a corner only. KLayout reports that zero
  # distance as degenerate pairs; 1 dbu smaller copies give a real pair there.
  sing = nil
  if o[:singular] && !edges_in && (kind == :ext || (kind == :int && !pb))
    d = SVRF_DBU
    sing = if pb
      pa.sized(-d).separation(pb.sized(-d), 3 * d)
    elsif kind == :int
      pa.sized(-d).isolated(3 * d)
    else
      pa.sized(-d).space(3 * d)
    end
    sing = sing.with_length(nil, 4 * d, both) unless o[:abut_0]
    # The smaller copies carry no nets: keep the contacts found with them.
    sing = sing.interacting(ep.with_distance(nil, d / 2).polygons(2 * d)) if o[:net]
  end
  # Edges that coincide over a length, unless EXT SINGULAR has them already.
  flush = nil
  if pb && o[:abut_0] && lo.nil? && kind != :int && !(sing && o[:region])
    zero = ep.with_distance(nil, SVRF_DBU / 2.0).with_internal_angle(0)
    flush = zero.first_edges & zero.second_edges unless s_none?(zero)
    flush = nil if flush && s_none?(flush)
  end
  # Calibre reports corner-only (zero length) contacts only with SINGULAR,
  # but with ABUT edges that meet at an acute angle, whatever the lower bound.
  if lo || !o[:singular]
    acute = ep.with_distance(nil, SVRF_DBU / 2.0).with_internal_angle(0.001, 90.0) if o[:abut]
    ep = ep.with_distance(lo || SVRF_DBU / 2.0, nil)
    ep += acute if acute && !s_none?(acute)
  end
  ep = ep.with_internal_angle(0) if o[:para]
  ep = s_corner_to_edge(ep) if o[:corner_to_edge]
  ep = ep.with_angle(ortho, both) if o[:ortho_only]
  ep += s_flush_pairs(flush) if flush && !o[:region]
  return s_edges(a) - ep.first_edges if o[:negative]
  extra = s_check_extra(kind, pa, pb, lo, o) unless edges_in
  out = if o[:bracket] == :first && kind == :enc && o[:metric] == :projection && !edges_in
    s_enclosed_straight(ep.first_edges, pa, pb, lim)
  elsif o[:bracket] == :first
    ep.first_edges
  elsif o[:bracket] == :second
    ep.second_edges
  elsif o[:region]
    sing ? ep.polygons + sing.polygons(SVRF_DBU) : ep.polygons
  else
    sing ? ep + sing : ep
  end
  if flush && o[:region]
    w = 2 * SVRF_DBU
    out += (kind == :enc ? flush.extended(0, 0, 0, 2 * w) : flush.extended(0, 0, w, w)).merged
  end
  extra ? s_poly(out) + extra : out
end

# Edges as pairs with themselves.
def s_flush_pairs(edges)
  pairs = RBA::EdgePairs.new
  edges.data.each { |e| pairs.insert(RBA::EdgePair.new(e, e)) }
  s_layer(pairs)
end

# ENC [a] b < d OPPOSITE: near edges of b that are not orthogonal, KLayout
# measures at a right angle to them; Calibre measures straight out from a. found
# holds KLayout's result, kept for the other edges of a.
def s_enclosed_straight(found, pa, pb, d)
  skew = s_edges(pb).without_angle(ortho)
  return found if s_none?(skew)
  near = s_edges(pa).with_angle(ortho).interacting(skew.extended(d, d, d, d))
  return found if s_none?(near)
  sides = Hash.new { |h, k| h[k] = RBA::Edges.new }
  near.data.each { |e| sides[[e.dx <=> 0, e.dy <=> 0]].insert(e) }
  hits = sides.map do |(dx, dy), edges|
    e = s_layer(edges)
    gaps = e.extended(0, 0, d, 0) - pb
    # From the gaps back to the edge; contours run clockwise, so outward is left.
    back = ((d / SVRF_DBU).round - 1)
    e & s_layer(gaps.data.minkowski_sum(RBA::Edge.new(0, 0, dy * back, -dx * back)).merged)
  end
  hits.inject(found - near, :+)
end

# The result of a check with an empty operand.
def s_check_empty(kind, a, b, o)
  return s_edges(a) if o[:negative]
  return s_poly(a).merged if kind == :enc && o[:outside_also] && !a.edges?
  o[:bracket] ? s_no_edges : s_empty
end

# Edge parts of e outside r or on its boundary.
def s_out_part_or_on(e, r)
  e - s_in_part(e, r)
end

# Markers a check adds to its edge pairs: parts outside or on the other layer,
# and the zero distance pairs, as strips 4 dbu wide.
def s_check_extra(kind, pa, pb, lo, o)
  return nil unless pb
  d = 2 * SVRF_DBU
  parts = []
  if kind == :enc
    parts << pa - pb if o[:outside_also]
    parts << s_poly(pa.edges & pb.edges) if o[:overlap]
  elsif kind == :ext && o[:inside_also]
    parts << (pa & pb).edges.extended(0, 0, 0, 2 * d)
  elsif kind == :int && lo.nil? && o[:abut_0]
    # Shapes that abut from outside overlap by 0.
    abut = (pa.edges & pb.edges) - (pa & pb).edges
    parts << abut.extended(0, 0, d, d)
  end
  parts.inject { |x, y| x + y }
end

# The edge pairs whose shortest connection does not run through the interior
# of one of the solids.
def s_clear_pairs(ep, solids)
  return ep if s_none?(ep)
  links = {}
  ep.data.each do |p|
    c = s_shortest_link(p.first, p.second)
    links[p] = c if c.length > 1
  end
  all = RBA::Edges.new
  all.merged_semantics = false
  links.values.each { |c| all.insert(c) }
  blocked = {}
  solids.each do |s|
    core = s_flat(s_poly(s)).sized(-1)
    all.interacting(core).each { |c| blocked[c] = blocked[c.swapped_points] = true }
  end
  keep = RBA::EdgePairs.new
  ep.data.each { |p| keep.insert(p) unless blocked[links[p]] }
  s_layer(keep)
end

# CORNER TO EDGE: the pairs whose shortest connection runs from an end of the
# first edge to a point between the ends of the second one.
def s_corner_to_edge(ep)
  keep = RBA::EdgePairs.new
  ep.data.each do |p|
    a, b = p.first, p.second
    d = b.d
    near = [a.p1, a.p2].min_by { |q| b.euclidian_distance(q) }
    t = d.sprod(near - b.p1)
    next unless t > 0 && t < d.sq_length
    keep.insert(p) if b.euclidian_distance(near) <= [b.p1, b.p2].map { |q| a.euclidian_distance(q) }.min
  end
  s_layer(keep)
end

# The shortest connection of two edges; for parallel ones the middle of the
# part where they face each other.
def s_shortest_link(e, f)
  feet = lambda do |x, y|
    dx = y.p2.x - y.p1.x
    dy = y.p2.y - y.p1.y
    len2 = (dx * dx + dy * dy).to_f
    [x.p1, x.p2].map do |p|
      t = len2 > 0 ? ((p.x - y.p1.x) * dx + (p.y - y.p1.y) * dy) / len2 : 0.0
      t = [[t, 0.0].max, 1.0].min
      [p, RBA::Point.new((y.p1.x + t * dx).round, (y.p1.y + t * dy).round)]
    end
  end
  cand = feet.call(e, f) + feet.call(f, e).map(&:reverse)
  best = cand.map { |p, q| p.distance(q) }.min
  near = cand.select { |p, q| p.distance(q) <= best + 0.5 }
  mid = lambda { |k| RBA::Point.new(near.sum { |c| c[k].x } / near.size, near.sum { |c| c[k].y } / near.size) }
  RBA::Edge.new(mid.call(0), mid.call(1))
end

# -- density -------------------------------------------------------------------------
def s_bbox_layer(l)
  b = l.bbox
  return s_empty if b.empty?
  box = RBA::Box.new((b.left / SVRF_DBU).round, (b.bottom / SVRF_DBU).round,
                     (b.right / SVRF_DBU).round, (b.top / SVRF_DBU).round)
  s_layer(RBA::Region.new(box))
end

# Window start positions along one axis, as Calibre places them: from the
# boundary's low end in steps of s; the last window backs up to end on the
# boundary (BACKUP) or runs past it and is clipped.
def s_window_starts(lo0, hi0, w, s, backup)
  return [lo0] if hi0 - lo0 <= w + 1e-9
  n = ((hi0 - lo0 - w) / s + 1e-9).floor + 1
  starts = (0...n).map { |i| lo0 + i * s }
  tail = hi0 - w
  starts << (backup ? tail : starts.last + s) if starts.last < tail - 1e-9
  starts
end

# Evenly stepped runs [first, count] of window starts.
def s_window_runs(starts, s)
  runs = []
  starts.each do |x|
    if !runs.empty? && (x - (runs[-1][0] + runs[-1][1] * s)).abs < 1e-6
      runs[-1][1] += 1
    else
      runs << [x, 1]
    end
  end
  runs
end

# The window at x0, y0 if its density is within lo..hi.
def s_density_window(pa, bnd, lo, hi, window, x0, y0)
  box = RBA::Region.new(RBA::Box.new((x0 / SVRF_DBU).round, (y0 / SVRF_DBU).round,
                                     ((x0 + window) / SVRF_DBU).round, ((y0 + window) / SVRF_DBU).round))
  tot = (bnd.data & box).area
  return s_empty if tot <= 0
  d = (pa.data & box).area.to_f / tot
  (lo.nil? || d >= lo) && (hi.nil? || d < hi) ? s_layer(box) : s_empty
end

# DENSITY a lo..hi [WINDOW w [STEP s]] [BACKUP] [INSIDE OF LAYER x]. Without a
# window the whole boundary is one window; the output is the failing windows.
# Parts of windows outside the boundary do not count.
def s_density(a, lo, hi, window, step, within, backup)
  pa = s_poly(a)
  bnd = within ? s_poly(within) : extent
  if window.nil?
    tot = bnd.area
    return s_empty if tot <= 0.0
    d = (pa & bnd).area / tot
    ok = (lo.nil? || d >= lo) && (hi.nil? || d < hi)
    return ok ? s_bbox_layer(bnd) : s_empty
  end
  b = bnd.bbox
  return s_empty if b.empty?
  st = step || window
  # KLayout centres a window on its step cell; shift the origin to match.
  off = (window - st) / 2.0
  res = nil
  s_window_runs(s_window_starts(b.left, b.right, window, st, backup), st).each do |x0, nx|
    s_window_runs(s_window_starts(b.bottom, b.top, window, st, backup), st).each do |y0, ny|
      # with_density selects nothing when its grid is a single window.
      part = if nx * ny == 1
               s_density_window(pa, bnd, lo, hi, window, x0, y0)
             else
               pa.with_density(lo || 0.0, hi || 1.000001, tile_size(window), tile_step(st),
                               tile_origin(x0 + off, y0 + off), tile_count(nx, ny),
                               tile_boundary(bnd), padding_ignore)
             end
      res = res ? res + part : part
    end
  end
  res & s_bbox_layer(bnd)
end

# DENSITY .. WINDOW w GRADIENT lo..hi ABSOLUTE: windows whose density differs
# from the next window of the row or column by an amount within the bound. A
# BACKUP window overlaps the one before it and is not compared with it.
def s_density_gradient(a, window, glo, ghi, within)
  bnd = within ? s_poly(within) : extent
  b = bnd.bbox
  return s_empty if b.empty?
  reg = s_poly(a).data
  dbu = lambda { |v| (v / SVRF_DBU).round }
  dens = {}
  s_window_starts(b.left, b.right, window, window, true).each_with_index do |x, i|
    s_window_starts(b.bottom, b.top, window, window, true).each_with_index do |y, j|
      box = RBA::Box.new(dbu.call(x), dbu.call(y), dbu.call(x + window), dbu.call(y + window))
      dens[[i, j]] = [box, reg.area(box).to_f / box.area]
    end
  end
  bad = RBA::Region.new
  dens.each do |(i, j), (box, d)|
    [[i + 1, j], [i, j + 1]].each do |k|
      nb = dens[k]
      next if nb.nil? || nb[0].overlaps?(box)
      g = (d - nb[1]).abs
      next unless (glo.nil? || g >= glo) && (ghi.nil? || g < ghi)
      bad.insert(box)
      bad.insert(nb[0])
    end
  end
  s_layer(bad)
end

# -- connectivity measurements ---------------------------------------------------------
def s_net_key(p)
  p.properties.values.first
end

# NET AREA RATIO a b.. lo..hi: shapes of a on nets whose area(a) / (sum of b
# areas) is within the bound; nets without b are skipped. Operands arrive
# netted.
def s_net_ratio(a, bs, lo, hi)
  num = Hash.new(0.0)
  den = Hash.new(0.0)
  a.data.each { |p| num[s_net_key(p)] += p.area }
  bs.each { |b| b.data.each { |p| den[s_net_key(p)] += p.area } }
  keep = RBA::Region.new
  a.data.each do |p|
    d = den[s_net_key(p)]
    next if d <= 0
    r = num[s_net_key(p)] / d
    keep.insert(p) if (lo.nil? || r >= lo) && (hi.nil? || r < hi)
  end
  s_layer(keep)
end

# DFM PROPERTY y l w [SQUARES = LENGTH(l)/LENGTH(w)] lo..hi: polygons of y by
# the length ratio of the l and w edges that touch them.
def s_squares(y, l, w, lo, hi)
  le = s_edges(l).data
  we = s_edges(w).data
  keep = RBA::Region.new
  s_poly(y).data.each do |p|
    pr = RBA::Region.new(p)
    wl = we.interacting(pr).length.to_f
    next if wl <= 0
    r = le.interacting(pr).length.to_f / wl
    keep.insert(p) if (lo.nil? || r >= lo) && (hi.nil? || r < hi)
  end
  s_layer(keep)
end

# -- drawn data ---------------------------------------------------------------------------
# DRAWN SKEW: drawn edges that are neither orthogonal nor at 45 degrees.
# Taken from the shapes as drawn: merging snaps crossing points to the grid.
# raw changes a layer in place, so it runs on a copy.
def s_drawn_skew(layers)
  SVRF_MEMO.fetch(:drawn_skew) do
    skew = layers.reject { |l| s_none?(l) }.map { |l| l.dup.raw.edges.without_angle(ortho).without_angle(diagonal_only) }
    SVRF_MEMO[:drawn_skew] = skew.inject(:+) || s_no_edges
  end
end

def s_extent_of(layers)
  return extent if layers.empty?
  um = layers.map(&:bbox).inject(RBA::DBox.new) { |acc, b| acc + b }
  um.empty? ? s_empty : s_layer(RBA::Region.new(um.to_itype(SVRF_DBU)))
end

# -- antenna: step-wise connectivity and NET AREA RATIO ------------------------------
SVRF_ACC = {}
SVRF_STEP_NETTERS = {}
SVRF_SUMS = {}

# The shapes of a layer with their net at step k, merged per net: overlapping
# drawn shapes would count twice.
SVRF_STEP_NETS = {}
def a_nets(k, name)
  SVRF_STEP_NETS.fetch([k, name]) { SVRF_STEP_NETS[[k, name]] = lay(name).nets(a_netter(k)).merged }
end

# Netter holding the first k CONNECT statements of the antenna deck.
def a_netter(k)
  SVRF_STEP_NETTERS.fetch(k) do
    n = netter
    SVRF_STEPS[0, k].each { |c| c.call(n) }
    SVRF_STEP_NETTERS[k] = n
  end
end

# Area (um^2) and perimeter (um) of a layer per net at step k.
def a_net_sums(k, name)
  SVRF_SUMS.fetch([k, name]) do
    h = Hash.new { |hh, kk| hh[kk] = [0.0, 0.0] }
    a_nets(k, name).data.each do |p|
      v = h[s_net_key(p)]
      v[0] += p.area * SVRF_DBU * SVRF_DBU
      v[1] += p.perimeter * SVRF_DBU
    end
    SVRF_SUMS[[k, name]] = h
  end
end

def a_acc(name)
  lay(name)
  SVRF_ACC.fetch(name)
end

# NET AREA RATIO first .. gate: per gate shape, expr (or area(first) /
# area(gate)) on its net plus the accumulated value of acc. Returns the shapes
# of the first layer on nets with a gate within lo..hi; stores the per-gate
# values under key for later ACCUMULATE.
def a_ratio(k, key, layers, lo, hi, acc, expr)
  sums = layers.map { |l| [l, a_net_sums(k, l)] }.to_h
  first = layers.first
  gate = layers.last
  prev = acc ? a_acc(acc) : {}
  values = {}
  bad = {}
  a_nets(k, gate).data.each do |g|
    net = s_net_key(g)
    a = {}
    p = {}
    layers.each do |l|
      v = sums[l].fetch(net, [0.0, 0.0])
      a[l] = v[0]
      p[l] = v[1]
    end
    next if a[gate] <= 0.0
    gid = g.bbox.to_s
    v = (expr ? expr.call(a, p) : a[first] / a[gate]) + prev.fetch(gid, 0.0)
    values[gid] = v
    bad[net] = true if (lo.nil? || v >= lo) && (hi.nil? || v < hi)
  end
  SVRF_ACC[key] = values
  keep = RBA::Region.new
  a_nets(k, first).data.each { |p| keep.insert(p) if bad[s_net_key(p)] }
  s_layer(keep)
end
