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
  nets = SVRF_NETS.fetch(anchor) { SVRF_NETS[anchor] = lay(anchor).nets(s_netter(comp)) }
  nets.and(s_poly(x), props_copy)
end

def s_layer(region)
  DRC::DRCLayer.new(self, region)
end

def s_empty
  s_layer(RBA::Region.new)
end

def s_poly(x)
  return x.polygons if x.edge_pairs?
  return x.extended(0, 0, SVRF_DBU, SVRF_DBU) if x.edges?
  x
end

def s_edges(x)
  return x.edges if x.edge_pairs?
  return x if x.edges?
  x.edges
end

# -- boolean -------------------------------------------------------------------
# Parts of edges e strictly inside, or strictly outside, region r: edges on
# r's boundary belong to neither. Edges#inside_part and #outside_part are not
# used: in deep mode they lose every edge of a subcell checked against a
# top-level region (KLayout 0.30.7).
def s_in_part(e, r)
  (e & r) - r.edges
end

def s_out_part(e, r)
  e - r
end

def s_and(a, b)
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
  s_poly(a) ^ s_poly(b)
end

def s_not(a, b)
  return s_edges(a) - s_edges(b) if a.edges? && b.edges?
  return a - s_in_part(a, s_poly(b)) if a.edges?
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
# selects by the number of b shapes.
def s_interact(a, b, neg, lo = nil, hi = nil)
  s_counted(s_sel_input(a), s_sel_input(b), neg, lo, hi)
end

# INTERACT ... SINGULAR ONLY: shapes of a that meet b in single points only.
def s_interact_singular(a, b)
  pa = s_poly(a)
  pb = s_poly(b)
  c = pa.interacting(pb).not_overlapping(pb)
  c.not_interacting(c.edges & pb.edges)
end

def s_inside(a, b, neg)
  aa = s_sel_input(a)
  neg ? aa.not_inside(s_poly(b)) : aa.inside(s_poly(b))
end

def s_outside(a, b, neg)
  aa = s_sel_input(a)
  neg ? aa.not_outside(s_poly(b)) : aa.outside(s_poly(b))
end

def s_enclose(a, b, neg)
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
  near = (s_point_mark?(a) || s_point_mark?(b)) ? pa : pa.not_overlapping(pb)
  touching = s_counted(near, pb, false, lo, hi)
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

# WITH EDGE: polygons with (a count of) edges of e on their boundary.
def s_with_edge(a, e, neg, lo = nil, hi = nil)
  pa = s_poly(a)
  sel = s_counted(pa, s_edges(e), false, lo, hi)
  neg ? pa - sel : sel
end

def s_expand_edge(e, inside, outside, ext, joined)
  s_edges(e).extended(ext, ext, outside, inside, joined)
end

def s_length(e, lo, hi, neg)
  ee = s_edges(e)
  neg ? ee.without_length(lo, hi) : ee.with_length(lo, hi)
end

def s_angle(e, lo, hi, neg)
  ee = s_edges(e)
  neg ? ee.without_angle(lo || 0.0, hi || 180.0) : ee.with_angle(lo || 0.0, hi || 180.0)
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

# HOLES a [INNER | EMPTY]: INNER/EMPTY keep holes with nothing inside, judged
# per hole; nested holes would merge into one polygon before the test.
def s_holes(a, inner, empty, lo, hi)
  pa = s_poly(a)
  h = pa.holes
  h = h.raw.not_overlapping(pa).merged if inner || empty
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

def s_with_text(a, texts, pattern, neg)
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
# GOOD enclosure sets (s1/s3 and s2/s4 are opposite sides, either way round).
# Calibre measures each side on its own, so the two axes are checked apart and
# notches of b at the rectangle's corners do not count.
def s_rect_enc(a, b, goods, outside_also)
  pa = s_poly(a).rectangles
  pb = s_poly(b)
  cand = outside_also ? pa : pa.interacting(pb)
  good = nil
  goods.each do |s1, s2, s3, s4|
    dx = [s1, s3].max
    dy = [s2, s4].max
    [[dx, dy], [dy, dx]].uniq.each do |x, y|
      sel = cand.interacting(cand.raw.sized(x, 0).inside(pb))
      sel = sel.interacting(cand.raw.sized(0, y).inside(pb))
      good = good ? good + sel : sel
    end
  end
  good ? cand - good : cand
end

def s_size(a, d, mode, within, step)
  pa = s_poly(a)
  if within
    # SIZE BY d INSIDE OF w STEP s: n steps of s, each clipped to w. KLayout's
    # incremental sizing does the same in one call (d is the total).
    st = step || d.abs
    n = (d.abs / st).ceil
    raise "SIZE INSIDE OF with a negative size is not supported" if d < 0
    # The first step is taken here: sized_inside clips its input to w, which
    # would drop a shape that only touches w.
    w = s_poly(within)
    first = pa.sized(st) & w
    return first if n <= 1
    total = ((n - 1) * st / SVRF_DBU).round
    return DRC::DRCLayer.new(self, first.data.sized_inside(w.data, total, n - 1).merged)
  end
  case mode
    when :underover then pa.sized(-d).sized(d)
    when :overunder then pa.sized(d).sized(-d)
    else pa.sized(d)
  end
end

# -- dimensional checks -----------------------------------------------------------
# kind :int, :ext or :enc. o carries: metric (:projection, :square), angle
# (ABUT < angle), singular, region, measure_all, notch, bracket (:first or
# :second edges out), outside_also, inside_also, overlap, para, ortho_only,
# net (:eq or :ne, operands already netted), corner_to_edge.
def s_check(kind, a, b, lo, hi, o)
  edges_in = a.edges? || (b && b.edges?)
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
  run = lambda do |more|
    case kind
      when :int then pb ? pa.overlap(pb, *args, *more) : pa.width(*args, *more)
      when :ext then pb ? pa.separation(pb, *args, *more) : (o[:notch] ? pa.notch(*args, *more) : pa.space(*args, *more))
      when :enc then pa.enclosed(pb, *args, *more)
      end
  end
  ep = run.call([])
  ep += pa.enclosed(pb, *args) if o[:inside_also] && pb && kind == :ext
  # SINGULAR: shapes that touch at a corner only. KLayout reports that zero
  # distance as degenerate pairs; 1 dbu smaller copies give a real pair there.
  sing = nil
  if o[:singular] && kind == :ext && !edges_in
    d = SVRF_DBU
    sing = pb ? pa.sized(-d).separation(pb.sized(-d), 3 * d) : pa.sized(-d).space(3 * d)
  end
  # Calibre reports corner-only (zero length) contacts only with SINGULAR.
  ep = ep.with_distance(SVRF_DBU / 2.0, nil) unless o[:singular]
  ep = ep.with_distance(lo, nil) if lo
  ep = ep.with_internal_angle(0) if o[:para]
  ep = ep.with_angle(ortho, both) if o[:ortho_only]
  extra = nil
  if kind == :enc && !edges_in
    extra = pa - pb if o[:outside_also]
    coinc = s_poly(pa.edges & pb.edges)
    extra = extra ? extra + coinc : coinc if o[:overlap]
  end
  out = if o[:bracket] == :first
    ep.first_edges
  elsif o[:bracket] == :second
    ep.second_edges
  elsif o[:region]
    sing ? ep.polygons + sing.polygons(SVRF_DBU) : ep.polygons
  else
    sing ? ep + sing : ep
  end
  if o[:corner_to_edge]
    face = run.call([projection]).polygons.sized(SVRF_DBU)
    out = s_poly(out) - face
  end
  extra ? s_poly(out) + extra : out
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
      part = pa.with_density(lo || 0.0, hi || 1.000001, tile_size(window), tile_step(st),
                             tile_origin(x0 + off, y0 + off), tile_count(nx, ny),
                             tile_boundary(bnd), padding_ignore)
      res = res ? res + part : part
    end
  end
  res & s_bbox_layer(bnd)
end

# DENSITY .. WINDOW w GRADIENT lo..hi ABSOLUTE: windows whose density differs
# from a neighbouring window by an amount within the bound.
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
      next unless nb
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
def s_drawn_skew(layers)
  e = layers.map(&:edges).inject(:+)
  e.without_angle(ortho).without_angle(diagonal_only)
end

def s_extent_of(layers)
  r = layers.inject(nil) { |acc, l| acc ? acc + l : l }
  r ? s_bbox_layer(r) : extent
end

# -- antenna: step-wise connectivity and NET AREA RATIO ------------------------------
SVRF_ACC = {}
SVRF_STEP_NETTERS = {}
SVRF_SUMS = {}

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
    lay(name).nets(a_netter(k)).data.each do |p|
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
  lay(gate).nets(a_netter(k)).data.each do |g|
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
  lay(first).nets(a_netter(k)).data.each { |p| keep.insert(p) if bad[s_net_key(p)] }
  s_layer(keep)
end
