# Expand a Calibre TVF deck to SVRF using its own default options.
# usage: tclsh tvf_expand.tcl <deck.tvf> > out.svrf
set ::out {}
proc emit {s} { lappend ::out $s }
proc VERBATIM {text} { emit [uplevel 1 [list subst -nocommands $text]] }
proc RULECHECK {name body} {
  emit "$name \{"
  uplevel 1 $body
  emit "\}"
}
proc @ {args} { emit "@ [join $args " "]" }
proc SETLAYER {args} { emit [join $args " "] }
proc OUTLAYER {args} { emit "OUTLAYER [join $args " "]" }
proc unknown {args} { emit [join $args " "] }
namespace eval tvf { proc VERBATIM {t} { ::VERBATIM $t } }
set src [open [lindex $argv 0]]; set text [read $src]; close $src
set text [regsub {^#! *tvf\n} $text ""]
if {[catch {eval $text} err]} { puts stderr "TVF error: $err\n$::errorInfo"; exit 1 }
puts [join $::out "\n"]
