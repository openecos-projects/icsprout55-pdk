require 'etc'

$stdout.sync = true

ly = RBA::Layout.new
ly.read($input)
top_name = $topcell || $top_cell
top = top_name ? ly.cell(top_name) : ly.top_cell
raise "Top cell '#{top_name}' not found in #{$input}" unless top
dbu = ly.dbu
m2d = RBA::CplxTrans.new(dbu).inverted
chip = top.dbbox
threads = $threads ? $threads.to_i : Etc.nprocessors

l_act       = ly.layer(2, 1)
l_act_dm    = ly.layer(2, 2)
l_act_blk   = ly.layer(2, 3)
l_nw        = ly.layer(9, 1)
l_poly      = ly.layer(41, 1)
l_poly_dm   = ly.layer(41, 2)
l_poly_blk  = ly.layer(41, 3)
l_m1        = ly.layer(81, 1)
l_m1_dm     = ly.layer(81, 2)
l_m1_blk    = ly.layer(81, 3)
l_m2        = ly.layer(82, 1)
l_m2_dm     = ly.layer(82, 2)
l_m2_blk    = ly.layer(82, 3)
l_m3        = ly.layer(83, 1)
l_m3_dm     = ly.layer(83, 2)
l_m3_blk    = ly.layer(83, 3)
l_m4        = ly.layer(84, 1)
l_m4_dm     = ly.layer(84, 2)
l_m4_blk    = ly.layer(84, 3)
l_m5        = ly.layer(85, 1)
l_m5_dm     = ly.layer(85, 2)
l_m5_blk    = ly.layer(85, 3)
l_t4m2      = ly.layer(103, 1)
l_t4m2_dm   = ly.layer(103, 2)
l_t4m2_blk  = ly.layer(103, 3)
l_indall    = ly.layer(302, 12)
l_grblk     = ly.layer(353, 12)
l_sringblk  = ly.layer(354, 13)
l_nodrc     = ly.layer(357, 12)
l_chipblk   = ly.layer(351, 12)
l_fuseall   = ly.layer(292, 12)
l_logo      = ly.layer(355, 12)
l_dmyblk    = ly.layer(359, 12)
l_nw1res    = ly.layer(9, 4)
l_ct        = ly.layer(72, 1)
l_bmim      = ly.layer(140, 1)

class FillReceiver < RBA::TileOutputReceiver
  def initialize(fill_cell, pat_idx, fc_box, rstep, cstep, origin)
    @fill_cell = fill_cell
    @pat_idx = pat_idx
    @fc_box = fc_box
    @rstep = rstep
    @cstep = cstep
    @origin = origin
  end
  def put(ix, iy, tile, obj, dbu, clip)
    @fill_cell.fill_region(obj, @pat_idx, @fc_box, @rstep, @cstep, @origin)
  end
end

def run_tiled_fill(ly, top, chip, dbu, m2d, threads, name, dm_layer, tile_w, pitch, stagger, origin_xy, inputs, expr)
  pat = ly.create_cell("#{name}_PAT")
  half = tile_w / 2.0
  pat.shapes(dm_layer).insert(m2d * RBA::DBox.new(-half, -half, half, half))
  holder = ly.create_cell("#{name}_FILL")
  ly.start_changes
  top.insert(RBA::CellInstArray.new(holder.cell_index, RBA::Trans.new(0, 0)))
  ly.end_changes

  fc_box = m2d * RBA::DBox.new(-half, -half, half, half)
  rstep  = m2d * RBA::DVector.new(pitch, stagger)
  cstep  = m2d * RBA::DVector.new(stagger, pitch)
  origin = m2d * RBA::DPoint.new(origin_xy[0], origin_xy[1])

  tp = RBA::TilingProcessor.new
  tp.frame = chip
  tp.dbu = dbu
  tp.threads = threads
  tp.tile_size(250.0, 250.0)
  tp.tile_border(20.0, 20.0)
  inputs.each { |k, lyr| tp.input(k, ly, top.cell_index, lyr) }
  tp.output("out", FillReceiver.new(holder, pat.cell_index, fc_box, rstep, cstep, origin))
  tp.queue(expr)
  begin
    ly.start_changes
    tp.execute("#{name} fill")
  ensure
    ly.end_changes
  end
end

# Dummy sizes, spacings and keep-outs follow the AADUM, PODUM, MnDUM and
# T4MnDUM rules of the foundry Calibre deck (rule names in the comments).
common_blk = {
  "indall" => l_indall,
  "grblk" => l_grblk,
  "sringblk" => l_sringblk,
  "nodrc" => l_nodrc,
  "chipblk" => l_chipblk,
  "fuseall" => l_fuseall,
  "logo" => l_logo,
  "dmyblk" => l_dmyblk,
}

um = lambda { |v| (v / dbu).round }
# Keep-out band of width d on both sides of a layer's edges.
band = lambda { |name, d| "(#{name}.sized(#{um.call(d)}) - #{name}.sized(-#{um.call(d)}))" }
edge_m = um.call(3.0)

# AADUM 1x1 um at 1.6 um pitch (AADUM_W_1, AADUM_S_2).
run_tiled_fill(
  ly, top, chip, dbu, m2d, threads,
  "ACT_DM", l_act_dm, 1.0, 1.6, 0.0, [0.5, 0.5],
  common_blk.merge("act" => l_act, "act_blk" => l_act_blk, "poly" => l_poly, "nw" => l_nw,
                   "nw1res" => l_nw1res, "ct" => l_ct),
  "var m = _frame - _frame.sized(-#{edge_m});
   var r = (_tile & _frame) - m
     - act.sized(#{um.call(1.6)}) - poly.sized(#{um.call(1.6)})
     - #{band.call('nw', 0.3)} - nw1res.sized(#{um.call(0.6)}) - fuseall.sized(#{um.call(2.0)})
     - logo.sized(#{um.call(0.1)}) - indall.sized(#{um.call(2.0)}) - #{band.call('chipblk', 0.6)}
     - act_blk.sized(#{um.call(2.0)}) - dmyblk.sized(#{um.call(2.0)}) - ct.sized(#{um.call(1.0)})
     - sringblk - grblk - nodrc;
   _output(out, r)"
)  # AADUM_S_4 .. S_13, AADUM_R_1

# PODUM 0.92x0.92 um at 1.6 um pitch (PODUM_W_1, PODUM_S_2).
run_tiled_fill(
  ly, top, chip, dbu, m2d, threads,
  "POLY_DM", l_poly_dm, 0.92, 1.6, 0.0, [0.4, 0.4],
  common_blk.merge("poly" => l_poly, "poly_blk" => l_poly_blk, "act" => l_act, "nw" => l_nw,
                   "nw1res" => l_nw1res, "ct" => l_ct),
  "var m = _frame - _frame.sized(-#{edge_m});
   var r = (_tile & _frame) - m
     - act.sized(#{um.call(0.8)}) - poly.sized(#{um.call(0.8)})
     - #{band.call('nw', 0.3)} - nw1res.sized(#{um.call(0.6)}) - logo.sized(#{um.call(0.1)})
     - indall.sized(#{um.call(2.0)}) - #{band.call('chipblk', 0.6)}
     - poly_blk.sized(#{um.call(2.0)}) - dmyblk.sized(#{um.call(2.0)}) - ct.sized(#{um.call(1.0)})
     - fuseall - sringblk - grblk - nodrc;
   _output(out, r)"
)  # PODUM_S_4 .. S_12, PODUM_R_1

# MnDUM 1x1 um at 1.3 um pitch, 3 um from Mn (MnDUM_W_1, S_3, S_4);
# T4M2DUM 1x1 um at 1.4 um pitch, 0.6 um from T4M2 (T4MnDUM_W_1, S_3, S_4).
[
  ["M1_DM", l_m1, l_m1_dm, l_m1_blk, 1.3, 3.0, [0.3, 0.3]],
  ["M2_DM", l_m2, l_m2_dm, l_m2_blk, 1.3, 3.0, [0.9, 0.9]],
  ["M3_DM", l_m3, l_m3_dm, l_m3_blk, 1.3, 3.0, [0.3, 0.9]],
  ["M4_DM", l_m4, l_m4_dm, l_m4_blk, 1.3, 3.0, [0.9, 0.3]],
  ["M5_DM", l_m5, l_m5_dm, l_m5_blk, 1.3, 3.0, [0.6, 0.6]],
  ["T4M2_DM", l_t4m2, l_t4m2_dm, l_t4m2_blk, 1.4, 0.6, [1.0, 1.0]]
].each do |name, drw, dm, blk, pitch, sp, orig|
  run_tiled_fill(
    ly, top, chip, dbu, m2d, threads,
    name, dm, 1.0, pitch, 0.0, orig,
    common_blk.merge("drw" => drw, "blk" => blk, "bmim" => l_bmim),
    "var m = _frame - _frame.sized(-#{edge_m});
     var r = (_tile & _frame) - m - drw.sized(#{um.call(sp)})
       - fuseall.sized(#{um.call(3.0)}) - bmim.sized(#{um.call(2.0)}) - logo.sized(#{um.call(0.1)})
       - indall.sized(#{um.call(3.0)}) - #{band.call('chipblk', 2.5)}
       - blk.sized(#{um.call(2.0)}) - dmyblk.sized(#{um.call(2.0)})
       - sringblk - grblk - nodrc;
     _output(out, r)"
  )  # MnDUM_S_8 .. S_15
end

opts = RBA::SaveLayoutOptions.new
opts.write_context_info = false
ly.write($output, opts)
