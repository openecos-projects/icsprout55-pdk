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

  def self.on(v)
    v.nil? || !%w[false 0 no off].include?(v.to_s.strip.downcase)
  end
end
