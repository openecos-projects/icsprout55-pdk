# Shared by the ECC entry points of pv/klayout: finds the deck directory and runs a deck.
# (not a deck itself: the `_` prefix keeps it out of the file names ECC probes)
module Ics55Wrap
  def self.deck_dir(here)
    root = File.expand_path("../../..", File.dirname(here))      # <pdk root> (pv/klayout/<dir>/x -> root)
    [File.join(root, "tech", "klayout", "tech"), File.join(root, "libs.tech", "klayout", "tech")].find { |d| File.directory?(d) } ||
      raise("ICS55 KLayout decks not found below #{root} (tech/klayout/tech)")
  end

  # SVRF rule group of a rule name (see README.md)
  BEOL = '(?:SRCK|M\d+DUM|T4M2DUM|M[2-8]_|MET1|V[1-8]_|T4V2|RV_|RDL|T4M2_|COVER|DEUPAD|EFU|CB_|SL_|MOM)'

  # adds the cells, categories and items of the report database src to the report file target (same mapping
  # as the deck's sv_run_jobs merge)
  def self.add_to_report(target, src)
    rdb = RBA::ReportDatabase::new("")
    rdb.load(target)
    cells = {}
    rdb.each_cell { |c| cells[[c.name, c.variant]] = c }
    cats = {}
    rdb.each_category { |c| cats[c.name] = c }
    cmap = {}
    src.each_cell do |c|
      cmap[c.rdb_id] = (cells[[c.name, c.variant]] ||= rdb.create_cell(c.name, c.variant)).rdb_id
    end
    kmap = {}
    src.each_category do |c|
      unless cats[c.name]
        cats[c.name] = rdb.create_category(c.name)
        cats[c.name].description = c.description
      end
      kmap[c.rdb_id] = cats[c.name].rdb_id
    end
    src.each_item do |it|
      ni = rdb.create_item(cmap[it.cell_id], kmap[it.category_id])
      it.each_value { |v| ni.add_value(v) }
    end
    rdb.save(target)
  end

  def self.on(v)
    v.nil? || !%w[false 0 no off].include?(v.to_s.strip.downcase)
  end
end
