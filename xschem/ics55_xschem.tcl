# Tcl helpers of the icsprout55 xschem symbols (sourced by libs.tech/xschem/xschemrc).
#
#   ics55::models corner prelayout ?libs?   .lib / .include lines of the corner symbol
#   ics55::area w l / ics55::perim w l       diode area = w*l and pj = 2(w+l), in m^2 / m
#   ics55::rnom rsh dw dl ra w l             nominal resistance shown on the resistor symbols
#   ics55::momc lf nf bm tm                  nominal mom_2t capacitance shown on the symbol
#   ics55::mos_drc ...                       xschem "drc" attribute of the MOS symbols
#
# Values are SPICE numbers with units (0.5u). A value that is not a number (a .param
# name or an expression) is passed on to the netlist as a SPICE expression.

namespace eval ics55 {
    variable mul
    array set mul {a 1e-18 f 1e-15 p 1e-12 n 1e-9 u 1e-6 m 1e-3 k 1e3 meg 1e6 g 1e9 t 1e12}
}

# SPICE number -> double, or {} if it is not a plain number
proc ics55::num {v} {
    variable mul
    set v [string tolower [string trim $v]]
    if {[regexp {^([-+]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:e[-+]?[0-9]+)?)(meg|[afpnumkgt])?[a-z]*$} $v -> n s]} {
        if {$s eq {}} {return [expr {double($n)}]}
        return [expr {$n * $mul($s)}]
    }
    return {}
}

proc ics55::fmt {x} {return [format %.6g $x]}

proc ics55::area {w l} {
    set a [num $w]; set b [num $l]
    if {$a eq {} || $b eq {}} {return "'($w)*($l)'"}
    return [fmt [expr {$a * $b}]]
}

proc ics55::perim {w l} {
    set a [num $w]; set b [num $l]
    if {$a eq {} || $b eq {}} {return "'2*(($w)+($l))'"}
    return [fmt [expr {2.0 * ($a + $b)}]]
}

proc ics55::eng {x unit} {
    if {$x eq {}} {return ?}
    set ax [expr {abs($x)}]
    foreach {lim m s} {1e9 1e-9 G 1e6 1e-6 M 1e3 1e-3 k 1 1 {} 1e-3 1e3 m 1e-6 1e6 u 1e-9 1e9 n \
                       1e-12 1e12 p 1e-15 1e15 f 0 1e18 a} {
        if {$ax >= $lim} {return "[format %.4g [expr {$x * $m}]]$s$unit"}
    }
    return "0$unit"
}

# nominal resistance of the resistor models (R at 0 V and 25 C, mr = 1):
#   rsh * (l*ra*0.9 - 2 dl) / (w*ra*0.9 - 2 dw)    (0.9: the model shrink scale_r)
proc ics55::rnom {rsh dw dl ra w l} {
    set w [num $w]; set l [num $l]
    if {$w eq {} || $l eq {}} {return ?}
    set weff [expr {$w * $ra * 0.9 - 2.0 * $dw}]
    set leff [expr {$l * $ra * 0.9 - 2.0 * $dl}]
    if {$weff <= 0} {return ?}
    return [eng [expr {$rsh * $leff / $weff}] Ω]
}

# nominal capacitance of mom_2t (the cf expression of libs.tech/ngspice/mom/mom.ckt at 0 V,
# 25 C, no mismatch: C = cf / 2)
proc ics55::momc {lf nf bm tm} {
    set lf [num $lf]
    if {$lf eq {} || ![string is integer -strict $nf] || ![string is integer -strict $bm] ||
        ![string is integer -strict $tm]} {return ?}
    set nm [expr {$tm - $bm + 1}]
    set L [expr {$lf * 1e6}]
    if {$bm == 1} {
        set cf [expr {((0.207291*$nm-4.85047E-2)*$L+(1.05962E-2*$nm-4.827941E-4))*$nf-((9.935717E-3*$nm+7.69893E-2)*$L+(1.65152E-3*$nm-8.03382E-2))}]
    } else {
        set cf [expr {((0.199407*$nm-3.597274E-3)*$L+(1.34357E-2*$nm-0.018116))*$nf-((1.965032E-3*$nm+0.169599)*$L+(2.51922E-2*$nm-0.306621))}]
    }
    set cf [expr {max($cf * 1.04e-15, 1e-18)}]
    return [eng [expr {$cf / 2.0}] F]
}

# .lib lines of the corner symbol. corner: tt ff ss fs sf (or the MOS section names fnsp /
# snfp / mc); the passive devices have tt / ff / ss only (tt for fs / sf, mc for mc).
# libs: comma separated libs.ref library names whose spice/<lib>.spice is included (none:
# no library).
proc ics55::models {corner {prelayout 0} args} {
    set corner [string tolower $corner]
    switch -- $corner {
        fs - fnsp {set mos fnsp_mos; set pas tt}
        sf - snfp {set mos snfp_mos; set pas tt}
        mc        {set mos mc_mos; set pas mc}
        tt - ff - ss {set mos ${corner}_mos; set pas $corner}
        default {
            puts stderr "ics55::models: unknown corner '$corner', using tt"
            set mos tt_mos; set pas tt
        }
    }
    if {$prelayout ne {} && $prelayout ne 0} {
        # contact to poly edge capacitance of pre-layout simulation: <corner>_mos_pre
        # (= <corner>_mos followed by the vendor pre_layout section)
        append mos _pre
    }
    set lib $::ICS55_MODELS/ICsprout_55LLULP1225_V1p1_hsp.lib
    set out "** ICS55 models, corner $corner\n"
    append out ".lib $lib $mos\n"
    foreach kind {dio res mom var bjt} {
        append out ".lib $lib ${pas}_$kind\n"
    }
    foreach l [split [join $args ,] ,] {
        set l [string trim $l]
        if {$l eq {} || $l eq {none}} continue
        append out ".include $::ICS55_LIBS_REF/$l/spice/$l.spice\n"
    }
    return $out
}

# MOS size check (xschem "drc" attribute): l >= lmin, w / nf >= wmin
proc ics55::mos_drc {name symname model w l nf lmin wmin} {
    set res {}
    set w [num $w]; set l [num $l]
    if {$w eq {} || $l eq {} || ![string is integer -strict $nf] || $nf < 1} {return $res}
    set fw [format %.4g [expr {$w / $nf * 1e6}]]
    set l [format %.4g [expr {$l * 1e6}]]
    if {$l < $lmin - 1e-9} {append res "$name ($model): l = ${l}u < lmin = ${lmin}u\n"}
    if {$fw < $wmin - 1e-9} {append res "$name ($model): w/nf = ${fw}u < wmin = ${wmin}u\n"}
    return $res
}
