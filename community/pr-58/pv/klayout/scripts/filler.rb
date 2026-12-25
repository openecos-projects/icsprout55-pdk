# ECC entry point for the dummy fill (see ../README.md): tech/klayout/tech/ics55_fill.py (density aware AA / PO / M1-M5 / T4M2).
#   klayout -b -r filler.rb -rd input=<gds> -rd output=<gds> [-rd topcell=<cell>] [-rd threads=N]
load File.join(File.dirname(File.expand_path(__FILE__)), "..", "drc", "_wrap.rb")
dir = Ics55Wrap.deck_dir(File.expand_path(__FILE__))
raise "filler.rb: -rd input= and -rd output= are required" unless $input && $output
py = File.join(dir, "ics55_fill.py")
RBA::Interpreter.python_interpreter.load_file(py)

# ECC counts the fill as instances inside cells named <LAYER>_DM_FILL. ics55_fill.py places its dummies as (arrays of)
# instances of pattern cells <TOP>_FILL_<LAYER>_<size> in the top cell: collect those instances, per layer, in a
# <LAYER>_DM_FILL cell that the top cell instantiates once. The geometry does not change.
ly = RBA::Layout.new
ly.read($output)
top = $topcell ? ly.cell($topcell) : ly.top_cell
raise "filler.rb: top cell #{$topcell.inspect} not found in #{$output}" unless top
holders = {}
moved = 0
top.each_inst.to_a.each do |inst|
  m = /_FILL_(AA|PO|M[1-5]|T4M2)_/.match(ly.cell(inst.cell_index).name)
  next unless m
  layer = { "AA" => "ACT", "PO" => "POLY" }.fetch(m[1], m[1])   # the layer names ECC's step JSON uses
  holder = (holders[layer] ||= ly.create_cell("#{layer}_DM_FILL"))
  n = inst.size
  holder.insert(inst.cell_inst)
  top.erase(inst)
  moved += n
end
holders.each_value { |h| top.insert(RBA::CellInstArray.new(h.cell_index, RBA::Trans.new(0, 0))) }
if moved > 0
  opt = RBA::SaveLayoutOptions.new
  opt.write_context_info = false
  ly.write($output, opt)
end
puts "filler.rb: #{moved} dummy instances moved into #{holders.keys.sort.map { |k| k + '_DM_FILL' }.join(', ')}"
