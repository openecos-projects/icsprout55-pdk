#-----------------------------------------------------------------------------
# Magic Tcl device toolkit for icsprout55 (ICsprout 55LLULP 1P6M)
#
# Sourced by ics55.magicrc (and used as LibreLane MAGIC_PDK_SETUP). Provides
# parameterized device generators ("gencells", Magic's toolkit framework, in the
# style of the sky130A / ihp-sg13g2 toolkits) for the ICS55 devices that the
# Magic technology (ics55.tech) extracts:
#
#   MOSFET  nm1p2_{svt,lvt,hvt}_lp  pm1p2_{svt,lvt,hvt}_lp  nnat1p2_lp
#           nm2p5_lp  pm2p5_lp  nnat2p5_lp            (TGOX, 2.5 V)
#           nmod3p3_lp  pmod3p3_lp  nnatod3p3_lp      (TGOX + OD, 2.5 V overdriven)
#   diode   dio_1p2_np_pw{,_lvt,_hvt}_lp  dio_1p2_pp_nw{,_lvt,_hvt}_lp
#           dio_2p5_np_pw_lp  dio_2p5_pp_nw_lp
#   poly R  re_npo_2t  re_ppo_2t  re_npo_sab_2t  re_ppo_sab_2t  re_hrpo_2t
#   taps    ptap  ntap  (one tap contact patch)  pguard  nguard  (rings)
#   RF      nm1p2_{svt,lvt,hvt}_rf  pm1p2_{svt,lvt,hvt}_rf  (RF layout of the core MOS)
#           ind_tm2  (square spiral inductor, T4M2 + RDL overpass; layout only)
#   (also, layout only: well / native diodes, BJTs, varactors, see hacking/magic/devices.md)
#
# Batch use (any Magic, also -dnull):
#   magic::gencell ics55::nm1p2_svt_lp M1 w 1.0 l 0.06 nf 2
# creates the cell nm1p2_svt_lp_<hash> and places it as instance M1 in the edit cell.
# With a GUI the "Devices" menu opens the parameter dialog. In magic -dnull batch runs
# magic::gencell cannot place the cell (its pushstack / popstack leaves the box in the
# device cell); use the equivalent
#   ics55::gencell nm1p2_svt_lp M1 w 1.0 l 0.06 nf 2
# or draw a device straight into the edit cell (no subcell):
#   ics55::draw nm1p2_svt_lp w 1.0 l 0.06 nf 2 doports 1
#
# Parameter names follow the device models (libs.tech/ngspice, hspice) and the vendor
# CDF: lengths in um, w = TOTAL gate width (as the model's w, divided into nf fingers),
# l, nf, m (m copies are drawn as extra fingers on the same diffusion). The full
# parameter list, terminal order and the rule each dimension comes from are in
# hacking/magic/devices.md. Every dimension below is a rule of the Calibre DRC deck
# (icsprout55-pdk/pv/DRC, the rule names are given); nothing is relaxed. The drawing
# is cut exact: contacts and vias are painted as single 0.09 um cuts, as ics55.tech
# reads them from GDS, so the Magic layout streams out exactly as drawn.
#-----------------------------------------------------------------------------

namespace eval ics55 {
    namespace path {::tcl::mathop ::tcl::mathfunc}

    # Design rules (um). Name -> value; the deck rule is in the comment.
    variable R
    array set R {
        grid        0.005
        ct          0.09
        ct_s        0.11
        ct_s_arr    0.14
        ct_aa_enc   0.015
        ct_aa_enc2  0.03
        ct_po_enc   0.01
        ct_po_enc2  0.04
        ct_po_aa_s  0.065
        ct_gate_s   0.055
        ct_gate_s_mv 0.09
        ct_m1_enc2  0.04
        ct_m1_enc   0.03
        m1_w        0.09
        m1_s        0.09
        m1_eol_s    0.12
        m1_a        0.042
        m2_w        0.10
        m2_a        0.052
        v_w         0.09
        v_m1_enc2   0.04
        v_m2_enc    0.005
        v_m2_enc2   0.02
        po_w        0.06
        po_s        0.12
        po_ext      0.14
        po_ext_nat  0.32
        po_aa_s     0.05
        po_head_gap 0.10
        aa_s        0.11
        aa_s_tg     0.16
        imp_aa_enc  0.12
        imp_gate_sd 0.30
        imp_gate_po 0.16
        imp_po_enc  0.15
        imp_tap_enc 0.02
        imp_tap_s   0.02
        nw_aa_enc   0.15
        nw_aa_enc_tg 0.31
        nw_w        0.47
        tg_aa_enc   0.25
        tg_gate_sd  0.32
        psub_aa_enc 0.285
        psub_ring_s 0.10
        tap_w       0.15
        tg_psub_ext 0.47
        m1_s_wide   0.50
        ring_m1_s   0.15
        dio_mk_enc  0.10
        sab_ct_s    0.21
        sab_po_ext  0.21
        pores_ext   0.20
        res_imp_enc 0.18
        hrp_enc     0.20
        hrp_sab_ext 0.22
        hrp_pp_ovl  0.30
    }
    # grid        manufacturing grid of the vendor layouts
    # ct          CT_W_1      fixed contact size
    # ct_s        CT_S_1      contact space (one row / column)
    # ct_s_arr    CT_S_1a     contact space in arrays (CT with 3 neighbours closer than 0.15)
    # ct_aa_enc   CT_EN_2a    contact in AA, all sides
    # ct_aa_enc2  CT_EN_2b    contact in AA, two opposite sides
    # ct_po_enc   CT_EN_3a/b  contact in poly 0.01 with 0.04 on the two other sides
    # ct_po_aa_s  CT_S_3      contact on poly to AA
    # ct_gate_s   CT_S_4      contact on AA to gate poly, 1.2 V (vendor sdsGateCT 55n)
    # ct_gate_s_mv CT_S_5     contact on AA to gate, 2.5 V / OD (vendor 90n)
    # ct_m1_enc2  CT_EN_4b    M1 over contact on two opposite sides (0 on the others)
    # ct_m1_enc   CT_EN_4c    M1 over contact on all sides is 0.025; 0.03 used
    # m1_w / m1_s MET1_W_1 / MET1_S_1, m1_eol_s: MET1_S_5 dense line end space 0.11 (+5 nm)
    # m1_a        MET1_A_1    M1 area;  m2_w M2_W_1a, m2_a M2_A_1
    # v_*         V1_W_1, V1_EN_2b (M1 0.04 on two sides), V1_EN_5a/5b (M2 0.005 / 0.02)
    # po_w PO_W_1, po_s PO_S_1, po_ext PO_EX_2 (gate poly past AA), po_ext_nat PSUB_EX_1
    # po_aa_s     PO_S_11     field poly to AA
    # po_head_gap PO_S_14/15  L-shape poly (contact head) to AA in the same MOS 0.10
    # aa_s ACT_S_1, aa_s_tg ACT_S_1a
    # imp_aa_enc  NP_EN_2 / PP_EN_2   N+AA in PW by NP, P+AA in NW by PP
    # imp_gate_sd NP_EX_1     implant past the gate along source / drain (SNP_68 0.3)
    # imp_gate_po NP_EX_1a    implant past AA at the gate ends (SNP_68 0.16)
    # imp_po_enc  NP_EN_3 / PP_EN_3   implant over field poly
    # imp_tap_enc NP_EN_1 / PP_EN_1   pickup AA by its implant
    # imp_tap_s   NP_S_3      NP to P+ pickup (PP to N+ pickup alike)
    # nw_aa_enc   ACT_EN_1 / ACT_EN_2, nw_aa_enc_tg ACT_EN_2a (NW interacting TG), nw_w NW1_W_1
    # tg_aa_enc   TG_EN_1 / TG_EN_2,   tg_gate_sd TG_EN_3
    # psub_aa_enc PSUB_EN_1   native MOS AA by PSUB, exactly 0.285
    # psub_ring_s PSUB_R_2 / PSUB_R_3  (PP of the ring and other AA kept outside PSUB)
    # tg_psub_ext TG_EX_3     TG past PSUB (or coincident)
    # m1_s_wide   MET1_S_3    M1 space when width and run >= 1.5
    # tap_w       pickup AA width: contact + 2 x CT_EN_2b
    # dio_mk_enc  DIODE marker past the diode AA (no rule, stays inside the pickup ring)
    # sab_ct_s    POLYres_S_2 / HRP_S_3   SAB to CT, exactly 0.21
    # sab_po_ext  SAB_EX_3 (0.21, POLYres_EX_2 0.2)  SAB past the resistor poly
    # pores_ext   POLYres_EX_1     POLYres marker past the resistor poly
    # res_imp_enc POLYres_EN_1     NP / PP over the resistor
    # hrp_enc HRP_EN_1, hrp_sab_ext HRP_EX_1, hrp_pp_ovl HRP_O_1 (PP into SAB, exactly 0.3)

    # MOS devices: polarity, gate type, oxide (core / mv), native, OD, min l / w
    # (max of the DRC minimum and the model's lmin / wmin over the 0.9 shrink).
    variable mosdev
    array set mosdev {
        nm1p2_svt_lp {pol n gate nfet      vt {}   ox core nat 0 od 0 lmin 0.06 wmin 0.12}
        nm1p2_lvt_lp {pol n gate nfetlvt   vt nvt1 ox core nat 0 od 0 lmin 0.06 wmin 0.12}
        nm1p2_hvt_lp {pol n gate nfethvt   vt nvt3 ox core nat 0 od 0 lmin 0.06 wmin 0.12}
        pm1p2_svt_lp {pol p gate pfet      vt {}   ox core nat 0 od 0 lmin 0.06 wmin 0.12}
        pm1p2_lvt_lp {pol p gate pfetlvt   vt pvt1 ox core nat 0 od 0 lmin 0.06 wmin 0.12}
        pm1p2_hvt_lp {pol p gate pfethvt   vt pvt3 ox core nat 0 od 0 lmin 0.06 wmin 0.12}
        nnat1p2_lp   {pol n gate nfetnat   vt {}   ox core nat 1 od 0 lmin 0.70 wmin 0.50}
        nm2p5_lp     {pol n gate mvnfet    vt {}   ox mv nat 0 od 0 lmin 0.28 wmin 0.21}
        pm2p5_lp     {pol p gate mvpfet    vt {}   ox mv nat 0 od 0 lmin 0.28 wmin 0.21}
        nnat2p5_lp   {pol n gate mvnfetnat vt {}   ox mv nat 1 od 0 lmin 2.00 wmin 0.50}
        nmod3p3_lp   {pol n gate mvnfetod  vt {}   ox mv nat 0 od 1 lmin 0.50 wmin 0.21}
        pmod3p3_lp   {pol p gate mvpfetod  vt {}   ox mv nat 0 od 1 lmin 0.40 wmin 0.21}
        nnatod3p3_lp {pol n gate mvnfetodnat vt {} ox mv nat 1 od 1 lmin 2.00 wmin 0.50}
    }

    # junction diodes: polarity, Vt marker, oxide
    variable diodev
    array set diodev {
        dio_1p2_np_pw_lp     {pol n type ndiode    vt {}   ox core}
        dio_1p2_np_pw_lvt_lp {pol n type ndiodelvt vt nvt1 ox core}
        dio_1p2_np_pw_hvt_lp {pol n type ndiodehvt vt nvt3 ox core}
        dio_1p2_pp_nw_lp     {pol p type pdiode    vt {}   ox core}
        dio_1p2_pp_nw_lvt_lp {pol p type pdiodelvt vt pvt1 ox core}
        dio_1p2_pp_nw_hvt_lp {pol p type pdiodehvt vt pvt3 ox core}
        dio_2p5_np_pw_lp     {pol n type mvndiode  vt {}   ox mv}
        dio_2p5_pp_nw_lp     {pol p type mvpdiode  vt {}   ox mv}
    }

    # poly resistors: body type, implant, salicide block, high-R; min w / l
    variable resdev
    array set resdev {
        re_npo_2t     {type rnpo    imp nimp sab 0 hrp 0 wmin 0.40 lmin 0.40}
        re_ppo_2t     {type rppo    imp pimp sab 0 hrp 0 wmin 0.40 lmin 0.40}
        re_npo_sab_2t {type rnposab imp nimp sab 1 hrp 0 wmin 0.40 lmin 0.42}
        re_ppo_sab_2t {type rpposab imp pimp sab 1 hrp 0 wmin 0.40 lmin 0.42}
        re_hrpo_2t    {type rhrpo   imp pimp sab 1 hrp 1 wmin 2.00 lmin 1.40}
    }

    # metal resistors (MET AND METres): body type, metal, min width (Mn_W_1), min area (Mn_A_1)
    variable mresdev
    array set mresdev {
        re_m1_2t  {type rm1 met m1 wmin 0.09 amin 0.042}
        re_m2_2t  {type rm2 met m2 wmin 0.10 amin 0.052}
        re_m3_2t  {type rm3 met m3 wmin 0.10 amin 0.052}
        re_m4_2t  {type rm4 met m4 wmin 0.10 amin 0.052}
        re_m5_2t  {type rm5 met m5 wmin 0.10 amin 0.052}
        re_tm2_2t {type rm6 met m6 wmin 0.40 amin 0.40}
    }
}

#-----------------------------------------------------------------------------
# Menu (GUI only)
#-----------------------------------------------------------------------------

if [catch {set Opts(callback)}] {set Opts(callback) ""}
set Opts(callback) [subst {ics55::addtechmenu \$framename; $Opts(callback)}]

proc ics55::addtechmenu {framename} {
    if {[catch {${framename}.titlebar cget -height}]} {
        set layoutframe ${framename}.pane.top
    } else {
        set layoutframe ${framename}
    }
    if {[catch {magic::add_toolkit_menu $layoutframe "Devices" pdk}]} {return}
    foreach {lbl dev} {
        "nmos 1.2V svt" nm1p2_svt_lp  "nmos 1.2V lvt" nm1p2_lvt_lp  "nmos 1.2V hvt" nm1p2_hvt_lp
        "pmos 1.2V svt" pm1p2_svt_lp  "pmos 1.2V lvt" pm1p2_lvt_lp  "pmos 1.2V hvt" pm1p2_hvt_lp
        "native nmos 1.2V" nnat1p2_lp} {
        magic::add_toolkit_command $layoutframe $lbl "magic::gencell ics55::$dev" pdk
    }
    magic::add_toolkit_separator $layoutframe pdk
    foreach {lbl dev} {
        "nmos 2.5V" nm2p5_lp  "pmos 2.5V" pm2p5_lp  "native nmos 2.5V" nnat2p5_lp
        "nmos 2.5V OD 3.3V" nmod3p3_lp  "pmos 2.5V OD 3.3V" pmod3p3_lp
        "native nmos OD 3.3V" nnatod3p3_lp} {
        magic::add_toolkit_command $layoutframe $lbl "magic::gencell ics55::$dev" pdk
    }
    magic::add_toolkit_separator $layoutframe pdk
    foreach dev {dio_1p2_np_pw_lp dio_1p2_np_pw_lvt_lp dio_1p2_np_pw_hvt_lp
                 dio_1p2_pp_nw_lp dio_1p2_pp_nw_lvt_lp dio_1p2_pp_nw_hvt_lp
                 dio_2p5_np_pw_lp dio_2p5_pp_nw_lp} {
        magic::add_toolkit_command $layoutframe "diode $dev" "magic::gencell ics55::$dev" pdk
    }
    magic::add_toolkit_separator $layoutframe pdk
    foreach dev {re_npo_2t re_ppo_2t re_npo_sab_2t re_ppo_sab_2t re_hrpo_2t} {
        magic::add_toolkit_command $layoutframe "poly resistor $dev" "magic::gencell ics55::$dev" pdk
    }
    magic::add_toolkit_separator $layoutframe pdk
    foreach dev {nm1p2_svt_rf nm1p2_lvt_rf nm1p2_hvt_rf pm1p2_svt_rf pm1p2_lvt_rf pm1p2_hvt_rf} {
        magic::add_toolkit_command $layoutframe "RF MOS $dev" "magic::gencell ics55::$dev" pdk
    }
    magic::add_toolkit_command $layoutframe "spiral inductor ind_tm2" "magic::gencell ics55::ind_tm2" pdk
    magic::add_toolkit_separator $layoutframe pdk
    foreach {lbl dev} {"P+ substrate tap" ptap "N+ well tap" ntap
                       "P+ guard ring" pguard "N+ guard ring (in NW)" nguard} {
        magic::add_toolkit_command $layoutframe $lbl "magic::gencell ics55::$dev" pdk
    }
}

#-----------------------------------------------------------------------------
# Geometry helpers. Coordinates in um; everything is snapped to the 5 nm grid.
#-----------------------------------------------------------------------------

proc ics55::sn {x} {
    # nearest grid point
    return [format %.3f [expr {round($x / 0.005) * 0.005}]]
}
proc ics55::up {x} {
    return [format %.3f [expr {ceil($x / 0.005 - 1e-6) * 0.005}]]
}
proc ics55::dn {x} {
    return [format %.3f [expr {floor($x / 0.005 + 1e-6) * 0.005}]]
}

# paint a rectangle (um) and grow the running bounding box of its class
# SPICE number (1u, 60n, 0.5e-6, 2) -> float; spice2um: a length in um. A plain number
# below 1e-3 is taken as metres (SPICE), otherwise as um (gencell parameter).
proc ics55::spice2float {v} {
    set v [string tolower [string trim $v]]
    if {[regexp {^([-+0-9.eE]+)(meg|[afpnumkg])?} $v -> n s]} {
        array set mul {a 1e-18 f 1e-15 p 1e-12 n 1e-9 u 1e-6 m 1e-3 k 1e3 meg 1e6 g 1e9}
        if {$s == {}} {return [expr {double($n)}]}
        return [expr {$n * $mul($s)}]
    }
    error "ics55: not a number: $v"
}
proc ics55::spice2um {v} {
    set x [spice2float $v]
    if {![regexp {[a-zA-Z]$} [string trim $v]] && $x >= 1e-3} {return [sn $x]}
    return [sn [expr {$x * 1e6}]]
}

proc ics55::rect {type x1 y1 x2 y2 {cls {}}} {
    variable bbox
    set x1 [sn $x1]; set y1 [sn $y1]; set x2 [sn $x2]; set y2 [sn $y2]
    if {$x2 <= $x1 || $y2 <= $y1} {return}
    box values ${x1}um ${y1}um ${x2}um ${y2}um
    paint $type
    if {$cls != {}} {bb_add $cls $x1 $y1 $x2 $y2}
}

proc ics55::bb_add {cls x1 y1 x2 y2} {
    variable bbox
    if {![info exists bbox($cls)]} {
        set bbox($cls) [list $x1 $y1 $x2 $y2]
    } else {
        lassign $bbox($cls) a b c d
        set bbox($cls) [list [min $a $x1] [min $b $y1] [max $c $x2] [max $d $y2]]
    }
}
proc ics55::bb_get {cls} {
    variable bbox
    if {[info exists bbox($cls)]} {return $bbox($cls)}
    return {}
}
proc ics55::bb_union {args} {
    set r {}
    foreach b $args {
        if {$b == {}} continue
        if {$r == {}} {set r $b; continue}
        lassign $r a c e f
        lassign $b g h i j
        set r [list [min $a $g] [min $c $h] [max $e $i] [max $f $j]]
    }
    return $r
}
proc ics55::grow {b d {dy {}}} {
    if {$b == {}} {return {}}
    if {$dy == {}} {set dy $d}
    lassign $b x1 y1 x2 y2
    return [list [expr {$x1 - $d}] [expr {$y1 - $dy}] [expr {$x2 + $d}] [expr {$y2 + $dy}]]
}
proc ics55::rectb {type b {cls {}}} {
    lassign $b x1 y1 x2 y2
    rect $type $x1 $y1 $x2 $y2 $cls
}

# number of cuts of size c and space s that fit in length len
proc ics55::ncuts {len c s} {
    set n [expr {int(floor(($len + $s + 1e-6) / ($c + $s)))}]
    return [max $n 0]
}

# Contact cuts of type ctype in the region (x1,y1)-(x2,y2) (cut centres region already
# reduced by the enclosure). One row / column at the plain space; 2D arrays with
# three or more cuts in both directions at the array space (CT_S_1a). Cuts are
# centred; returns the bounding box of the cuts or {} if none fits.
proc ics55::cuts {ctype x1 y1 x2 y2 {c 0.09} {s 0.11} {sarr 0.14}} {
    set w [expr {$x2 - $x1}]
    set h [expr {$y2 - $y1}]
    set nx [ncuts $w $c $s]
    set ny [ncuts $h $c $s]
    if {$nx < 1 || $ny < 1} {return {}}
    if {$nx >= 2 && $ny >= 2 && ($nx >= 3 || $ny >= 3)} {
        set s $sarr
        set nx [ncuts $w $c $s]
        set ny [ncuts $h $c $s]
        if {$nx >= 2 && $ny >= 2 && $nx < 3 && $ny < 3} {
            # 2 x 2 does not need the array space
            set s 0.11
        }
    }
    set sx [expr {$nx * $c + ($nx - 1) * $s}]
    set sy [expr {$ny * $c + ($ny - 1) * $s}]
    set ox [dn [expr {$x1 + ($w - $sx) / 2.0}]]
    set oy [dn [expr {$y1 + ($h - $sy) / 2.0}]]
    for {set i 0} {$i < $nx} {incr i} {
        for {set j 0} {$j < $ny} {incr j} {
            set cx [expr {$ox + $i * ($c + $s)}]
            set cy [expr {$oy + $j * ($c + $s)}]
            rect $ctype $cx $cy [expr {$cx + $c}] [expr {$cy + $c}]
        }
    }
    return [list $ox $oy [expr {$ox + $sx}] [expr {$oy + $sy}]]
}

# grow a metal rectangle in its long direction (or x if square) until area >= a
proc ics55::minarea {b a {dir {}}} {
    lassign $b x1 y1 x2 y2
    set w [expr {$x2 - $x1}]
    set h [expr {$y2 - $y1}]
    if {$w * $h >= $a - 1e-9} {return $b}
    if {$dir == {}} {set dir [expr {$w >= $h ? "x" : "y"}]}
    if {$dir == "x"} {
        set need [up [expr {$a / $h}]]
        set d [up [expr {($need - $w) / 2.0}]]
        return [list [expr {$x1 - $d}] $y1 [expr {$x2 + $d}] $y2]
    } elseif {$dir == "up"} {
        return [list $x1 $y1 $x2 [expr {$y1 + [up [expr {$a / $w}]]}]]
    } elseif {$dir == "down"} {
        return [list $x1 [expr {$y2 - [up [expr {$a / $w}]]}] $x2 $y2]
    } else {
        set need [up [expr {$a / $w}]]
        set d [up [expr {($need - $h) / 2.0}]]
        return [list $x1 [expr {$y1 - $d}] $x2 [expr {$y2 + $d}]]
    }
}

# port label on a shape (only with the parameter doports 1)
proc ics55::pin {name type b} {
    variable portnum
    lassign $b x1 y1 x2 y2
    box values [sn $x1]um [sn $y1]um [sn $x2]um [sn $y2]um
    label $name c $type
    incr portnum
    port make $portnum
}

proc ics55::reset {} {
    variable bbox
    variable portnum
    array unset bbox
    set portnum 0
}

#-----------------------------------------------------------------------------
# Pickup (tap) ring around the box b (the inner edge of the ring AA is b).
#   pol  p: P+ pickup in PW (psd), n: N+ pickup (nsd, needs NW drawn by the caller)
#   mv   1: inside TGOX (mvpsd / mvnsd)
# Returns the outer box of the ring AA. Draws AA, implant, contacts, M1.
#-----------------------------------------------------------------------------
proc ics55::ring {b pol mv {term {}} {doports 0}} {
    variable R
    set tw $R(tap_w)
    if {$pol == "p"} {
        set dt [expr {$mv ? "mvpsd" : "psd"}]; set ct [expr {$mv ? "mvpsc" : "psc"}]; set imp pimp
    } else {
        set dt [expr {$mv ? "mvnsd" : "nsd"}]; set ct [expr {$mv ? "mvnsc" : "nsc"}]; set imp nimp
    }
    lassign $b x1 y1 x2 y2
    set x1 [dn $x1]; set y1 [dn $y1]; set x2 [up $x2]; set y2 [up $y2]
    set X1 [expr {$x1 - $tw}]; set Y1 [expr {$y1 - $tw}]
    set X2 [expr {$x2 + $tw}]; set Y2 [expr {$y2 + $tw}]
    set sides [list \
        [list $X1 $Y1 $X2 $y1] [list $X1 $y2 $X2 $Y2] \
        [list $X1 $y1 $x1 $y2] [list $x2 $y1 $X2 $y2]]
    foreach s $sides {
        rectb $dt $s ring
        rectb m1 $s ringm1
    }
    # implant: the pickup AA enclosed by imp_tap_enc on both sides
    set e $R(imp_tap_enc)
    rect $imp [expr {$X1 - $e}] [expr {$Y1 - $e}] [expr {$X2 + $e}] [expr {$y1 + $e}]
    rect $imp [expr {$X1 - $e}] [expr {$y2 - $e}] [expr {$X2 + $e}] [expr {$Y2 + $e}]
    rect $imp [expr {$X1 - $e}] [expr {$y1 - $e}] [expr {$x1 + $e}] [expr {$y2 + $e}]
    rect $imp [expr {$x2 - $e}] [expr {$y1 - $e}] [expr {$X2 + $e}] [expr {$y2 + $e}]
    # contacts: rows over the full width at top and bottom, columns between them
    set c $R(ct); set en $R(ct_aa_enc2)
    cuts $ct [expr {$X1 + $en}] [expr {$Y1 + $en}] [expr {$X2 - $en}] [expr {$y1 - $en}]
    cuts $ct [expr {$X1 + $en}] [expr {$y2 + $en}] [expr {$X2 - $en}] [expr {$Y2 - $en}]
    set cy1 [expr {$y1 - $en + $R(ct_s)}]
    set cy2 [expr {$y2 + $en - $R(ct_s)}]
    cuts $ct [expr {$X1 + $en}] $cy1 [expr {$x1 - $en}] $cy2
    cuts $ct [expr {$x2 + $en}] $cy1 [expr {$X2 - $en}] $cy2
    if {$doports && $term != {}} {
        pin $term m1 [lindex $sides 1]
    }
    return [list $X1 $Y1 $X2 $Y2]
}

#-----------------------------------------------------------------------------
# MOSFET
#   Vertical gate fingers, current along x. Each source / drain column has one column
#   of contacts covered by a 0.09 um M1 strip (CT_EN_4b). Gate contacts on poly heads
#   above (gc top) or below (gc bottom) the diffusion, joined by an M1 bar. sdconn 1
#   joins the sources with an M1 bar on the other side and the drains with an M2 bar
#   over via1 on every drain strip. guard 1 draws a pickup ring (bulk B).
#-----------------------------------------------------------------------------

proc ics55::mos_defaults {dev} {
    variable mosdev
    array set d $mosdev($dev)
    return [list w $d(wmin) l $d(lmin) nf 1 m 1 gc top sdconn 1 guard 1 doports 0 \
                lmin $d(lmin) wmin $d(wmin) class mosfet]
}

proc ics55::mos_convert {parameters} {
    # SPICE (xschem, magic::netlist_to_layout) -> gencell parameters
    set p [dict create]
    dict for {k v} $parameters {
        switch -nocase $k {
            w - l {dict set p [string tolower $k] [ics55::spice2um $v]}
            nf - m {dict set p [string tolower $k] [expr {int($v)}]}
            mr {dict set p m [expr {int($v)}]}
            default {dict set p $k $v}
        }
    }
    return $p
}

proc ics55::mos_dialog {dev parameters} {
    magic::add_entry w "Total width W (um)" $parameters
    magic::add_entry l "Length L (um)" $parameters
    magic::add_entry nf "Fingers nf" $parameters
    magic::add_entry m "Multiplier m (extra fingers)" $parameters
    magic::add_selectlist gc "Gate contacts" {top bottom} $parameters top
    magic::add_checkbox sdconn "Connect sources (M1) and drains (M2)" $parameters
    magic::add_checkbox guard "Add pickup ring (bulk)" $parameters
    magic::add_checkbox doports "Add ports (D G S B)" $parameters
}

proc ics55::mos_check {dev parameters} {
    variable mosdev
    array set d $mosdev($dev)
    set l [dict get $parameters l]
    set w [dict get $parameters w]
    set nf [expr {max(1, int([dict get $parameters nf]))}]
    set m [expr {max(1, int([dict get $parameters m]))}]
    if {$l < $d(lmin)} {puts stderr "$dev: l $l < $d(lmin), set to $d(lmin)"; set l $d(lmin)}
    if {$l > 100.0} {puts stderr "$dev: l $l > 100, set to 100"; set l 100.0}
    set l [up $l]
    set fw [dn [expr {double($w) / $nf}]]
    if {$fw < $d(wmin)} {
        puts stderr "$dev: finger width $fw < $d(wmin), set to $d(wmin)"
        set fw $d(wmin)
    }
    if {$d(nat) && $fw > 100.0} {set fw 100.0}
    set w [format %.3f [expr {$fw * $nf}]]
    dict set parameters l $l
    dict set parameters w $w
    dict set parameters nf $nf
    dict set parameters m $m
    if {[lsearch {top bottom} [dict get $parameters gc]] < 0} {dict set parameters gc top}
    return $parameters
}

proc ics55::mos_draw {dev parameters} {
    variable R
    variable mosdev
    array set d $mosdev($dev)
    reset
    set l [dict get $parameters l]
    set nf [dict get $parameters nf]
    set m [dict get $parameters m]
    set fw [dn [expr {[dict get $parameters w] / double($nf)}]]
    set gc [dict get $parameters gc]
    set sdconn [dict get $parameters sdconn]
    set guard [dict get $parameters guard]
    set doports [dict get $parameters doports]
    set mv [expr {$d(ox) == "mv"}]
    set nfing [expr {$nf * $m}]

    if {$d(pol) == "n"} {
        set diff [expr {$mv ? "mvndiff" : "ndiff"}]
        set dct  [expr {$mv ? "mvndc" : "ndc"}]
        set imp nimp
    } else {
        set diff [expr {$mv ? "mvpdiff" : "pdiff"}]
        set dct  [expr {$mv ? "mvpdc" : "pdc"}]
        set imp pimp
    }
    set c $R(ct)
    set ctg [expr {$mv ? $R(ct_gate_s_mv) : $R(ct_gate_s)}]
    set sdin [expr {2 * $ctg + $c}]
    set sdend [expr {$R(ct_aa_enc2) + $c + $ctg}]
    set pitch [expr {$l + $sdin}]
    set aax2 [expr {2 * $sdend + $nfing * $l + ($nfing - 1) * $sdin}]
    set gext [expr {$d(nat) ? $R(po_ext_nat) : $R(po_ext)}]
    set hh [expr {$c + 2 * $R(ct_po_enc2)}]
    set hgap $R(po_head_gap)
    if {$d(nat)} {set hgap [max $hgap [expr {$R(po_ext_nat) - $hh + 0.01}]]}
    set hw [max $l [expr {$c + 2 * $R(ct_po_enc)}]]

    # mirror y for bottom gate contacts: draw with gate heads on top in a local frame
    # (y' = fw - y) by swapping the coordinates through ys
    set flip [expr {$gc == "bottom"}]
    proc ::ics55::Y {y} [list expr "\$y"]
    if {$flip} {proc ::ics55::Y {y} [list expr "$fw - \$y"]}
    proc ::ics55::R4 {type x1 y1 x2 y2 {cls {}}} {
        set a [Y $y1]; set b [Y $y2]
        rect $type $x1 [min $a $b] $x2 [max $a $b] $cls
    }
    proc ::ics55::B4 {x1 y1 x2 y2} {
        set a [Y $y1]; set b [Y $y2]
        return [list $x1 [min $a $b] $x2 [max $a $b]]
    }

    # diffusion
    R4 $diff 0 0 $aax2 $fw aa
    # gate fingers, heads, poly contacts
    set gcuts {}
    for {set i 0} {$i < $nfing} {incr i} {
        set gx1 [expr {$sdend + $i * $pitch}]
        set gx2 [expr {$gx1 + $l}]
        R4 poly $gx1 [expr {-$gext}] $gx2 [expr {$fw + $hgap}] poly
        R4 $d(gate) $gx1 0 $gx2 $fw
        set gm [expr {($gx1 + $gx2) / 2.0}]
        set hx1 [dn [expr {$gm - $hw / 2.0}]]
        set hx2 [expr {$hx1 + $hw}]
        set hy1 [expr {$fw + $hgap}]
        R4 poly $hx1 $hy1 $hx2 [expr {$hy1 + $hh}] poly
        set cx1 [dn [expr {$gm - $c / 2.0}]]
        set cy1 [expr {$hy1 + $R(ct_po_enc2)}]
        lappend gcuts [list $cx1 $cy1 [expr {$cx1 + $c}] [expr {$cy1 + $c}]]
    }
    # gate M1 bar over the poly contacts (0.04 past the end cuts, CT_EN_4b)
    lassign [lindex $gcuts 0] gx1 gy1
    lassign [lindex $gcuts end] - - gx2 gy2
    set gbar [list [expr {$gx1 - $R(ct_m1_enc2)}] $gy1 [expr {$gx2 + $R(ct_m1_enc2)}] $gy2]
    set gbar [minarea $gbar $R(m1_a) x]
    R4 m1 {*}$gbar m1
    foreach g $gcuts {R4 pc {*}$g}

    # source / drain contact columns
    set ny [ncuts [expr {$fw - 2 * $R(ct_aa_enc)}] $c $R(ct_s)]
    set span [expr {$ny * $c + ($ny - 1) * $R(ct_s)}]
    set cy0 [dn [expr {($fw - $span) / 2.0}]]
    set strips {}
    set dcuts {}
    for {set k 0} {$k <= $nfing} {incr k} {
        if {$k == 0} {
            set cx [expr {$R(ct_aa_enc2)}]
        } else {
            set cx [expr {$sdend + ($k - 1) * $pitch + $l + $ctg}]
        }
        set sy1 [expr {$cy0 - $R(ct_m1_enc2)}]
        set sy2 [expr {$cy0 + $span + $R(ct_m1_enc2)}]
        lappend strips [list $cx $sy1 [expr {$cx + $c}] $sy2]
        for {set j 0} {$j < $ny} {incr j} {
            set y [expr {$cy0 + $j * ($c + $R(ct_s))}]
            lappend dcuts [list $cx $y [expr {$cx + $c}] [expr {$y + $c}]]
        }
    }
    set eol $R(m1_eol_s)
    # MET1_A_1: strips grow away from the gate bar
    set st {}
    foreach s $strips {lappend st [minarea $s $R(m1_a) down]}
    set strips $st
    if {$sdconn} {
        # source bar below the diffusion (away from the gate bar), drains on M2
        set dbot [lindex [lindex $strips 0] 1]
        foreach s $strips {set dbot [min $dbot [lindex $s 1]]}
        set by2 [expr {$dbot - $eol}]
        set by1 [expr {$by2 - 0.12}]
        lassign [lindex $strips 0] sx1
        lassign [lindex $strips [expr {2 * ($nfing / 2)}]] - - sx2
        set sbar [minarea [list $sx1 $by1 $sx2 $by2] $R(m1_a) x]
        R4 m1 {*}$sbar m1
        for {set k 0} {$k <= $nfing} {incr k} {
            lassign [lindex $strips $k] x1 y1 x2 y2
            if {$k % 2 == 0} {
                R4 m1 $x1 $by1 $x2 $y2 m1
            } else {
                R4 m1 $x1 $y1 $x2 $y2 m1
            }
        }
        # drains: via1 at the bottom contact of every odd strip, one M2 bar
        set vy1 $cy0
        set vy2 [expr {$cy0 + $R(v_w)}]
        set dx1 {}; set dx2 {}
        for {set k 1} {$k <= $nfing} {incr k 2} {
            lassign [lindex $strips $k] x1
            R4 via1 $x1 $vy1 [expr {$x1 + $R(v_w)}] $vy2
            if {$dx1 == {}} {set dx1 $x1}
            set dx2 [expr {$x1 + $R(v_w)}]
        }
        set dbar [list [expr {$dx1 - $R(v_m2_enc2)}] [expr {$vy1 - $R(v_m2_enc)}] \
                       [expr {$dx2 + $R(v_m2_enc2)}] [expr {$vy2 + $R(v_m2_enc)}]]
        set dbar [minarea $dbar $R(m2_a) x]
        R4 m2 {*}$dbar m2
    } else {
        foreach s $strips {R4 m1 {*}$s m1}
    }
    foreach dc $dcuts {R4 $dct {*}$dc}

    # implant: AA past the outer gates by imp_gate_sd, past AA by imp_gate_po, field poly
    set aab [B4 0 0 $aax2 $fw]
    set exs [max $R(imp_aa_enc) [expr {$R(imp_gate_sd) - $sdend}]]
    set impb [bb_union [grow $aab $exs $R(imp_gate_po)] [grow [bb_get poly] $R(imp_po_enc)]]
    set impb [list [dn [lindex $impb 0]] [dn [lindex $impb 1]] [up [lindex $impb 2]] [up [lindex $impb 3]]]
    rectb $imp $impb imp
    foreach vt $d(vt) {rectb $vt $impb}
    set inner [bb_union $impb [grow [bb_get m1] $R(ring_m1_s)] [grow [bb_get m2] 0]]
    if {$mv} {set inner [bb_union $inner [grow $aab [expr {$R(aa_s_tg) - $R(imp_tap_s)}]]]}
    if {$d(nat)} {
        set psb [grow $aab $R(psub_aa_enc)]
        rectb psubmk $psb
        set inner [bb_union $inner [grow $psb $R(psub_ring_s)]]
    }
    set inner [grow $inner $R(imp_tap_s)]

    set outer [grow $impb 0]
    if {$guard} {
        set rp [expr {$d(pol) == "n" ? "p" : "n"}]
        set outer [ring $inner $rp $mv B $doports]
    }
    # well / thick oxide
    set wellb {}
    if {$d(pol) == "p"} {
        set e [expr {$mv ? $R(nw_aa_enc_tg) : $R(nw_aa_enc)}]
        set wellb [bb_union [grow $aab $e] [grow $outer $R(nw_aa_enc)]]
    }
    if {$mv} {
        set tgb [bb_union [grow $aab $R(tg_aa_enc)] $impb [grow $outer $R(nw_aa_enc)]]
        if {$d(nat)} {set tgb [bb_union $tgb [grow $psb $R(tg_psub_ext)]]}
        if {$wellb != {}} {set tgb [bb_union $tgb $wellb]; set wellb $tgb}
        set tgb [list [dn [lindex $tgb 0]] [dn [lindex $tgb 1]] [up [lindex $tgb 2]] [up [lindex $tgb 3]]]
        rectb tgox $tgb
        if {$d(od)} {rectb odmk $tgb}
    }
    if {$wellb != {}} {
        set wellb [list [dn [lindex $wellb 0]] [dn [lindex $wellb 1]] [up [lindex $wellb 2]] [up [lindex $wellb 3]]]
        rectb nwell $wellb
    }
    if {$doports} {
        pin G m1 [B4 {*}$gbar]
        if {$sdconn} {
            pin S m1 [B4 {*}$sbar]
            pin D m2 [B4 {*}$dbar]
        } else {
            pin S m1 [B4 {*}[lindex $strips 0]]
            pin D m1 [B4 {*}[lindex $strips 1]]
        }
    }
    return
}

#-----------------------------------------------------------------------------
# Junction diode: w x l diffusion with a contact array, DIODE marker, pickup ring of
# the other polarity (the well / substrate terminal).
#   n-diode (N+ in PW): PLUS = PW (ring), MINUS = N+
#   p-diode (P+ in NW): PLUS = P+, MINUS = NW (ring)
#-----------------------------------------------------------------------------

proc ics55::dio_defaults {dev} {
    return {w 0.5 l 0.5 guard 1 doports 0 wmin 0.12 lmin 0.32 class diode}
}
proc ics55::dio_convert {parameters} {
    set p [dict create]
    dict for {k v} $parameters {
        switch -nocase $k {
            w - l {dict set p [string tolower $k] [ics55::spice2um $v]}
            area {
                set a [expr {[ics55::spice2float $v] * 1e12}]
                set s [ics55::up [expr {sqrt($a)}]]
                dict set p w $s; dict set p l $s
            }
            default {dict set p $k $v}
        }
    }
    return $p
}
proc ics55::dio_dialog {dev parameters} {
    magic::add_entry w "Width (um)" $parameters
    magic::add_entry l "Length (um)" $parameters
    magic::add_checkbox guard "Add pickup ring" $parameters
    magic::add_checkbox doports "Add ports (PLUS MINUS)" $parameters
}
proc ics55::dio_check {dev parameters} {
    set w [max [dict get $parameters w] 0.12]
    set l [max [dict get $parameters l] 0.12]
    # ACT_A_1: AA area >= 0.0384
    if {$w * $l < 0.0384} {set l [up [expr {0.0384 / $w}]]}
    dict set parameters w [up $w]
    dict set parameters l [up $l]
    return $parameters
}
proc ics55::dio_draw {dev parameters} {
    variable R
    variable diodev
    array set d $diodev($dev)
    reset
    set w [dict get $parameters w]
    set l [dict get $parameters l]
    set guard [dict get $parameters guard]
    set doports [dict get $parameters doports]
    set mv [expr {$d(ox) == "mv"}]
    set dct [string map {diode dic} $d(type)]
    set imp [expr {$d(pol) == "n" ? "nimp" : "pimp"}]
    set aab [list 0 0 $w $l]
    rectb $d(type) $aab aa
    # contacts: 0.03 (CT_EN_2b) where there is room, 0.015 (CT_EN_2a) on a narrow side
    set ex [expr {$w >= 0.15 ? $R(ct_aa_enc2) : $R(ct_aa_enc)}]
    set ey [expr {$l >= 0.15 ? $R(ct_aa_enc2) : $R(ct_aa_enc)}]
    set cb [cuts $dct $ex $ey [expr {$w - $ex}] [expr {$l - $ey}]]
    # CT_EN_4d: 0.04 all round once the M1 is wider than 1 um
    set mb [minarea [grow $cb $R(ct_m1_enc2)] $R(m1_a)]
    rectb m1 $mb m1
    foreach {x1 y1 x2 y2} $cb break
    # repaint the cuts over the metal
    cuts $dct $ex $ey [expr {$w - $ex}] [expr {$l - $ey}]
    set impb [grow $aab $R(imp_aa_enc)]
    rectb $imp $impb
    foreach vt $d(vt) {rectb $vt $impb}
    rectb diodemk [grow $aab $R(dio_mk_enc)]
    lassign $mb mx1 my1 mx2 my2
    set ms [expr {min($mx2 - $mx1, $my2 - $my1) >= 1.5 ? $R(m1_s_wide) : $R(ring_m1_s)}]
    set inner [bb_union [grow $impb $R(imp_tap_s)] [grow $mb $ms]]
    if {$mv} {set inner [bb_union $inner [grow $aab $R(aa_s_tg)]]}
    set outer $impb
    set rp [expr {$d(pol) == "n" ? "p" : "n"}]
    set rterm [expr {$d(pol) == "n" ? "PLUS" : "MINUS"}]
    set dterm [expr {$d(pol) == "n" ? "MINUS" : "PLUS"}]
    if {$guard} {set outer [ring $inner $rp $mv $rterm $doports]}
    set wellb {}
    if {$d(pol) == "p"} {
        set e [expr {$mv ? $R(nw_aa_enc_tg) : $R(nw_aa_enc)}]
        set wellb [bb_union [grow $aab $e] [grow $outer $R(nw_aa_enc)]]
    }
    if {$mv} {
        set tgb [bb_union [grow $aab $R(tg_aa_enc)] [grow $outer $R(nw_aa_enc)]]
        if {$wellb != {}} {set wellb $tgb}
        rectb tgox $tgb
    }
    if {$wellb != {}} {rectb nwell $wellb}
    if {$doports} {pin $dterm m1 $mb}
    return
}

#-----------------------------------------------------------------------------
# Poly resistor: vertical body w x l (l = length of the resistor region: between the
# contact rows for the salicided re_npo_2t / re_ppo_2t, the SAB length for the others),
# contact heads at both ends, optional substrate pickup ring.
#-----------------------------------------------------------------------------

proc ics55::res_defaults {dev} {
    variable resdev
    array set d $resdev($dev)
    set w [expr {$d(hrp) ? 2.0 : 1.0}]
    return [list w $w l [expr {$d(hrp) ? 10.0 : 5.0}] guard 0 doports 0 \
                wmin $d(wmin) lmin $d(lmin) class resistor]
}
proc ics55::res_convert {parameters} {
    set p [dict create]
    dict for {k v} $parameters {
        switch -nocase $k {
            w - l {dict set p [string tolower $k] [ics55::spice2um $v]}
            default {dict set p $k $v}
        }
    }
    return $p
}
proc ics55::res_dialog {dev parameters} {
    magic::add_entry w "Width (um)" $parameters
    magic::add_entry l "Length (um)" $parameters
    magic::add_checkbox guard "Add substrate pickup ring" $parameters
    magic::add_checkbox doports "Add ports (PLUS MINUS)" $parameters
}
proc ics55::res_check {dev parameters} {
    variable resdev
    array set d $resdev($dev)
    set w [up [max [dict get $parameters w] $d(wmin)]]
    set l [up [max [dict get $parameters l] $d(lmin)]]
    if {$d(sab)} {
        # SAB_A_1: SAB area >= 0.8 (SAB is (w + 2 x 0.21) x l)
        set sw [expr {$w + 2 * 0.21}]
        if {$sw * $l < 0.8} {set l [up [expr {0.8 / $sw}]]}
    }
    dict set parameters w $w
    dict set parameters l $l
    return $parameters
}
proc ics55::res_draw {dev parameters} {
    variable R
    variable resdev
    array set d $resdev($dev)
    reset
    set w [dict get $parameters w]
    set l [dict get $parameters l]
    set guard [dict get $parameters guard]
    set doports [dict get $parameters doports]
    set c $R(ct)
    set e2 $R(ct_po_enc2)
    # the head beyond the resistor region: contact row (+ SAB to CT space)
    set gap [expr {$d(sab) ? $R(sab_ct_s) : 0.0}]
    set head [expr {$gap + $c + $e2}]
    set py1 [expr {-$head}]
    set py2 [expr {$l + $head}]
    rect poly 0 $py1 $w $py2 poly
    # body
    rect $d(type) 0 0 $w $l
    # contact rows
    set ex $e2
    set b1 [cuts pc $ex [expr {-$gap - $c}] [expr {$w - $ex}] [expr {-$gap}]]
    set b2 [cuts pc $ex [expr {$l + $gap}] [expr {$w - $ex}] [expr {$l + $gap + $c}]]
    set m1a [grow $b1 $R(ct_m1_enc2)]
    set m1b [grow $b2 $R(ct_m1_enc2)]
    set m1a [minarea $m1a $R(m1_a) down]
    set m1b [minarea $m1b $R(m1_a) up]
    rectb m1 $m1a m1
    rectb m1 $m1b m1
    cuts pc $ex [expr {-$gap - $c}] [expr {$w - $ex}] [expr {-$gap}]
    cuts pc $ex [expr {$l + $gap}] [expr {$w - $ex}] [expr {$l + $gap + $c}]
    set pb [list 0 $py1 $w $py2]
    if {$d(sab)} {
        set sb [list [expr {-$R(sab_po_ext)}] 0 [expr {$w + $R(sab_po_ext)}] $l]
        if {$d(hrp)} {set sb [list [expr {-$R(hrp_sab_ext)}] 0 [expr {$w + $R(hrp_sab_ext)}] $l]}
        rectb sab $sb
        # POLYres on the SAB resistors; the high-R poly is marked by HRPBLK (POLYres there
        # would need NP / PP over the body: POLYres_EN_1 / _R_1 against HRP_R_1)
        if {!$d(hrp)} {rectb polyres $sb}
    } else {
        rect polyres [expr {-$R(pores_ext)}] 0 [expr {$w + $R(pores_ext)}] $l
    }
    if {$d(hrp)} {
        rect hrpblk 0 0 $w $l
        set hb [grow $pb $R(hrp_enc)]
        rectb hrp $hb
        # P+ over the heads, 0.3 into the SAB
        set pe $R(imp_po_enc)
        rect pimp [expr {-$pe}] [expr {$py1 - $pe}] [expr {$w + $pe}] $R(hrp_pp_ovl)
        rect pimp [expr {-$pe}] [expr {$l - $R(hrp_pp_ovl)}] [expr {$w + $pe}] [expr {$py2 + $pe}]
        set impb [bb_union $hb [grow $pb $pe]]
    } else {
        set impb [bb_union [grow $pb $R(imp_po_enc)] [list [expr {-$R(res_imp_enc)}] 0 [expr {$w + $R(res_imp_enc)}] $l]]
        rectb $d(imp) $impb
    }
    if {$guard} {
        set inner [bb_union [grow $impb $R(imp_tap_s)] [grow [bb_get m1] $R(ring_m1_s)] \
                           [grow $pb $R(po_aa_s)]]
        if {$d(sab)} {set inner [bb_union $inner [grow $sb $R(sab_ct_s)]]}
        ring $inner p 0 SUB $doports
    }
    if {$doports} {
        pin PLUS m1 $m1b
        pin MINUS m1 $m1a
    }
    return
}

#-----------------------------------------------------------------------------
# Metal resistor: body w x l (marker METres over the metal) between two metal heads
# w x max(w, 0.5 um) with the ports; the heads are where wires connect.
#-----------------------------------------------------------------------------

proc ics55::mres_defaults {dev} {
    variable mresdev
    array set d $mresdev($dev)
    return [list w [max 1.0 $d(wmin)] l 10.0 doports 0 wmin $d(wmin) class resistor]
}
proc ics55::mres_dialog {dev parameters} {
    magic::add_entry w "Width (um)" $parameters
    magic::add_entry l "Length (um)" $parameters
    magic::add_checkbox doports "Add ports (PLUS MINUS)" $parameters
}
proc ics55::mres_check {dev parameters} {
    variable mresdev
    array set d $mresdev($dev)
    dict set parameters w [up [max [dict get $parameters w] $d(wmin)]]
    dict set parameters l [up [max [dict get $parameters l] $d(wmin)]]
    return $parameters
}
proc ics55::mres_draw {dev parameters} {
    variable mresdev
    array set d $mresdev($dev)
    reset
    set w [dict get $parameters w]
    set l [dict get $parameters l]
    set h [up [max $w 0.5 [expr {$d(amin) / $w}]]]
    rect $d(met) 0 [expr {-$h}] $w 0
    rect $d(type) 0 0 $w $l
    rect $d(met) 0 $l $w [expr {$l + $h}]
    if {[dict get $parameters doports]} {
        pin PLUS $d(met) [list 0 $l $w [expr {$l + $h}]]
        pin MINUS $d(met) [list 0 [expr {-$h}] $w 0]
    }
    return
}

#-----------------------------------------------------------------------------
# Taps and guard rings
#   ptap / ntap: one pickup patch w x l with a contact array (ntap draws its NW).
#   pguard / nguard: pickup ring around an inner opening w x l (nguard in NW).
#   mv 1: inside TGOX (pickups of 2.5 V devices).
#-----------------------------------------------------------------------------

proc ics55::tap_defaults {dev} {
    return {w 0.5 l 0.5 mv 0 doports 0 class tap}
}
proc ics55::tap_convert {parameters} {return $parameters}
proc ics55::tap_dialog {dev parameters} {
    if {[string match *guard $dev]} {
        magic::add_entry w "Inner width (um)" $parameters
        magic::add_entry l "Inner length (um)" $parameters
    } else {
        magic::add_entry w "Width (um)" $parameters
        magic::add_entry l "Length (um)" $parameters
    }
    magic::add_checkbox mv "2.5 V (inside TGOX)" $parameters
    magic::add_checkbox doports "Add port" $parameters
}
proc ics55::tap_check {dev parameters} {
    set min [expr {[string match *guard $dev] ? 0.5 : 0.15}]
    set w [up [max [dict get $parameters w] $min]]
    set l [up [max [dict get $parameters l] $min]]
    # ACT_A_1 for the patch
    if {![string match *guard $dev] && $w * $l < 0.0384} {set l [up [expr {0.0384 / $w}]]}
    dict set parameters w $w
    dict set parameters l $l
    return $parameters
}
proc ics55::tap_draw {dev parameters} {
    variable R
    reset
    set w [dict get $parameters w]
    set l [dict get $parameters l]
    set mv [dict get $parameters mv]
    set doports [dict get $parameters doports]
    set pol [expr {[string index $dev 0] == "p" ? "p" : "n"}]
    set term [expr {$pol == "p" ? "SUB" : "WELL"}]
    if {[string match *guard $dev]} {
        set outer [ring [list 0 0 $w $l] $pol $mv $term $doports]
    } else {
        if {$pol == "p"} {
            set dt [expr {$mv ? "mvpsd" : "psd"}]; set ct [expr {$mv ? "mvpsc" : "psc"}]; set imp pimp
        } else {
            set dt [expr {$mv ? "mvnsd" : "nsd"}]; set ct [expr {$mv ? "mvnsc" : "nsc"}]; set imp nimp
        }
        set aab [list 0 0 $w $l]
        rectb $dt $aab
        set en $R(ct_aa_enc2)
        set cb [cuts $ct $en $en [expr {$w - $en}] [expr {$l - $en}]]
        set mb [minarea [grow $cb $R(ct_m1_enc)] $R(m1_a)]
        rectb m1 $mb
        cuts $ct $en $en [expr {$w - $en}] [expr {$l - $en}]
        rectb $imp [grow $aab $R(imp_tap_enc)]
        set outer $aab
        if {$doports} {pin $term m1 $mb}
    }
    if {$pol == "n"} {
        set wb [grow $outer $R(nw_aa_enc)]
        # NW1_W_1
        lassign $wb x1 y1 x2 y2
        if {$x2 - $x1 < $R(nw_w)} {set d [expr {($R(nw_w) - ($x2 - $x1)) / 2.0}]; set wb [grow $wb $d 0]}
        lassign $wb x1 y1 x2 y2
        if {$y2 - $y1 < $R(nw_w)} {set d [expr {($R(nw_w) - ($y2 - $y1)) / 2.0}]; set wb [grow $wb 0 $d]}
        set wb [list [dn [lindex $wb 0]] [dn [lindex $wb 1]] [up [lindex $wb 2]] [up [lindex $wb 3]]]
        rectb nwell $wb
        if {$mv} {rectb tgox $wb}
    } elseif {$mv} {
        rectb tgox [grow $outer $R(nw_aa_enc)]
    }
    return
}

#-----------------------------------------------------------------------------
# Second set of devices (the KLayout PCells of extra2.py, polygon identical):
#   dio_1p2_np_psub_nt_lp / dio_2p5_np_psub_nt_lp   native N+ / P-sub (PSUB marker)
#   dio_1p2_nw_psub_lp                             N-well / P-sub
#   dio_1p2_dnw_psub_lp / dio_1p2_pw_dnw_lp / dio_1p2_np_pw_dnw_lp   deep N-well diodes
#   vnpn / vpnp 1p2 / 2p5, emitter 2 / 5 / 10 um   vertical BJTs (BJT marker)
#   var1p2_npd_nw_lp / var2p5_npd_nw_lp            N-poly varactors (VARAM marker)
# Layout only: the Magic tech has no extraction for them (no BJT / varactor / deep N-well
# device recognition; netgen compares nothing), see hacking/magic/devices.md. Rules:
# DNW_W_1 3.0, DNW_EN_1 1.0, DNW_O_1 0.4, DNW_S_3 0.8, DNW_R_3 (P+ tap in the isolated PW).
#-----------------------------------------------------------------------------
namespace eval ics55 {
    variable Y
    array set Y {nwr_gap 0.25 nwr_enc 0.20 pnp_col_s 0.20}
    variable dio2dev
    array set dio2dev {
        dio_1p2_np_psub_nt_lp npsub dio_2p5_np_psub_nt_lp npsub dio_1p2_nw_psub_lp nwsub
        dio_1p2_dnw_psub_lp dnwsub dio_1p2_pw_dnw_lp pwdnw dio_1p2_np_pw_dnw_lp nppwdnw
    }
    variable bjtdev
    array set bjtdev {}
    foreach t {vnpn vpnp} {
        foreach v {1p2 2p5} {
            foreach e {2 5 10} {
                set bjtdev(${t}${v}_${e}x_lp) [list pol [expr {$t == "vnpn" ? "n" : "p"}] mv [expr {$v == "2p5"}] e $e]
            }
        }
    }
    variable vardev
    array set vardev {var1p2_npd_nw_lp {mv 0 lmin 0.15} var2p5_npd_nw_lp {mv 1 lmin 0.5}}
}

# the junction diode of dio_draw (marker, optional PSUB); returns {aab mb outer wellb}
proc ics55::dcore {pol mv w l guard rterm dterm doports marker psub} {
    variable R
    set dct [expr {$mv ? "mv" : ""}]${pol}dic
    set dty [expr {$mv ? "mv" : ""}]${pol}diode
    set imp [expr {$pol == "n" ? "nimp" : "pimp"}]
    set aab [list 0 0 $w $l]
    rectb $dty $aab aa
    set ex [expr {$w >= 0.15 ? $R(ct_aa_enc2) : $R(ct_aa_enc)}]
    set ey [expr {$l >= 0.15 ? $R(ct_aa_enc2) : $R(ct_aa_enc)}]
    set cb [cuts $dct $ex $ey [expr {$w - $ex}] [expr {$l - $ey}]]
    set mb [minarea [grow $cb $R(ct_m1_enc2)] $R(m1_a)]
    rectb m1 $mb m1
    set impb [grow $aab $R(imp_aa_enc)]
    rectb $imp $impb
    rectb $marker [grow $aab $R(dio_mk_enc)]
    lassign $mb mx1 my1 mx2 my2
    set ms [expr {min($mx2 - $mx1, $my2 - $my1) >= 1.5 ? $R(m1_s_wide) : $R(ring_m1_s)}]
    set inner [bb_union [grow $impb $R(imp_tap_s)] [grow $mb $ms]]
    if {$mv} {set inner [bb_union $inner [grow $aab $R(aa_s_tg)]]}
    set pb {}
    if {$psub} {
        set pb [grow $aab $R(psub_aa_enc)]
        rectb psubmk $pb
        set inner [bb_union $inner [grow $pb $R(psub_ring_s)]]
    }
    set outer $impb
    set rp [expr {$pol == "n" ? "p" : "n"}]
    if {$guard} {set outer [ring $inner $rp $mv $rterm $doports]}
    set wellb {}
    if {$pol == "p"} {
        set e [expr {$mv ? $R(nw_aa_enc_tg) : $R(nw_aa_enc)}]
        set wellb [bb_union [grow $aab $e] [grow $outer $R(nw_aa_enc)]]
    }
    if {$mv} {
        set tgb [bb_union [grow $aab $R(tg_aa_enc)] [grow $outer $R(nw_aa_enc)]]
        if {$wellb != {}} {set wellb $tgb}
        if {$pb != {}} {set tgb [bb_union $tgb [grow $pb $R(tg_psub_ext)]]}
        rectb tgox $tgb
    }
    if {$wellb != {}} {rectb nwell $wellb}
    if {$doports && $dterm != {}} {pin $dterm m1 $mb}
    return [list $aab $mb $outer $wellb]
}

# N-well ring around b (the isolated P-well) with an N+ tap ring and the deep N-well; returns the outer NW box
proc ics55::nwring {b term doports {mv 0}} {
    variable Y
    set e $Y(nwr_enc)
    set bb [grow $b $e]
    set out [ring $bb n 0 $term $doports]
    set dnw [grow $out 0.4]
    set o [grow $dnw 1.0]
    lassign $b b0 b1 b2 b3
    lassign $o o0 o1 o2 o3
    rectb nwell [list $o0 $o1 $o2 $b1]
    rectb nwell [list $o0 $b3 $o2 $o3]
    rectb nwell [list $o0 $b1 $b0 $b3]
    rectb nwell [list $b2 $b1 $o2 $b3]
    rectb dnwell $dnw
    if {$mv} {rectb tgox [grow $o 0.47]}
    return $o
}

# small P+ tap in the isolated P-well (DNW_R_3)
proc ics55::ptap2 {b term doports} {
    variable R
    lassign $b b0 b1 b2 b3
    set a [list [expr {$b0 + 0.3}] [expr {$b1 + 0.3}] [expr {$b0 + 0.7}] [expr {$b1 + 0.7}]]
    rectb psd $a
    lassign $a a0 a1 a2 a3
    set e $R(ct_aa_enc2)
    set cb [cuts psc [expr {$a0 + $e}] [expr {$a1 + $e}] [expr {$a2 - $e}] [expr {$a3 - $e}]]
    set mb [minarea [grow $cb $R(ct_m1_enc2)] $R(m1_a)]
    rectb m1 $mb
    rectb pimp [grow $a $R(imp_aa_enc)]
    if {$doports && $term != {}} {pin $term m1 $mb}
    return $mb
}

proc ics55::dio2_defaults {dev} {
    return {w 0.5 l 0.5 guard 1 doports 0 wmin 0.12 lmin 0.32 class diode}
}
proc ics55::dio2_check {dev parameters} {
    variable dio2dev
    set k $dio2dev($dev)
    set mn 0.12
    switch $k {nwsub {set mn 1.0} dnwsub {set mn 3.0} pwdnw {set mn 1.5}}
    set w [max [dict get $parameters w] $mn]
    set l [max [dict get $parameters l] $mn]
    if {$w * $l < 0.0384} {set l [up [expr {0.0384 / $w}]]}
    dict set parameters w [up $w]
    dict set parameters l [up $l]
    return $parameters
}
proc ics55::dio2_draw {dev parameters} {
    variable R
    variable Y
    variable dio2dev
    set k $dio2dev($dev)
    set mv [string match *2p5* $dev]
    reset
    set w [dict get $parameters w]
    set l [dict get $parameters l]
    set guard [dict get $parameters guard]
    set doports [dict get $parameters doports]
    if {$k == "npsub"} {
        dcore n $mv $w $l $guard PLUS MINUS $doports diodemk 1
    } elseif {$k == "nppwdnw"} {
        lassign [dcore n 0 $w $l 1 PLUS MINUS $doports diodemk 0] aab mb outer wb
        nwring [grow $outer $Y(nwr_gap)] {} 0
    } elseif {$k == "nwsub"} {
        set e [expr {$Y(nwr_enc) + $R(nw_aa_enc)}]
        set nwb [list 0 0 $w $l]
        set aab [grow $nwb [expr {-$e}]]
        rectb nsd $aab aa
        lassign $aab a0 a1 a2 a3
        set en $R(ct_aa_enc2)
        set cb [cuts nsc [expr {$a0 + $en}] [expr {$a1 + $en}] [expr {$a2 - $en}] [expr {$a3 - $en}]]
        set mb [minarea [grow $cb $R(ct_m1_enc2)] $R(m1_a)]
        rectb m1 $mb m1
        rectb nimp [grow $aab $R(imp_aa_enc)]
        rectb nwell $nwb
        set dm [grow $nwb $R(dio_mk_enc)]
        rectb diodemk $dm
        if {$guard} {ring [grow $dm $Y(pnp_col_s)] p 0 PLUS $doports}
        if {$doports} {pin MINUS m1 $mb}
    } else {
        if {$k == "pwdnw"} {
            set hole [list 0 0 $w $l]
            set aab [grow $hole -0.3]
            rectb psd $aab aa
            lassign $aab a0 a1 a2 a3
            set ex $R(ct_aa_enc2)
            set cb [cuts psc [expr {$a0 + $ex}] [expr {$a1 + $ex}] [expr {$a2 - $ex}] [expr {$a3 - $ex}]]
            set mb [minarea [grow $cb $R(ct_m1_enc2)] $R(m1_a)]
            rectb m1 $mb m1
            rectb pimp [grow $aab $R(imp_aa_enc)]
            if {$doports} {pin PLUS m1 $mb}
        } else {
            set d0 [expr {$Y(nwr_enc) + $R(tap_w) + 0.4}]
            set hole [list $d0 $d0 [expr {$w - $d0}] [expr {$l - $d0}]]
            ptap2 $hole {} 0
        }
        set o [nwring $hole MINUS $doports]
        # the DNW box: the ring's outer NW box less 1.0
        set dnwb [grow $o -1.0]
        if {$k == "dnwsub"} {
            rectb diodemk [grow $dnwb $R(dio_mk_enc)]
            if {$guard} {ring [grow $o $Y(pnp_col_s)] p 0 PLUS $doports}
        } else {
            rectb diodemk [grow $hole -0.1]
        }
    }
    return
}

proc ics55::bjt_defaults {dev} {
    return {guard 1 doports 0 class bjt}
}
proc ics55::bjt_check {dev parameters} {
    return $parameters
}
proc ics55::bjt_draw {dev parameters} {
    variable R
    variable Y
    variable bjtdev
    array set d $bjtdev($dev)
    reset
    set e $d(e)
    set mv $d(mv)
    set doports [dict get $parameters doports]
    if {$d(pol) == "p"} {
        lassign [dcore p $mv $e $e 1 B E $doports bjtmk 0] aab mb outer wellb
        ring [grow $wellb $Y(pnp_col_s)] p $mv C $doports
    } else {
        lassign [dcore n $mv $e $e 1 B E $doports bjtmk 0] aab mb outer wellb
        nwring [grow $outer $Y(nwr_gap)] C $doports $mv
    }
    return
}

proc ics55::var_defaults {dev} {
    return {wr 2.0 lr 0.5 nf 1 guard 0 doports 0 class varactor}
}
proc ics55::var_convert {parameters} {
    set p [dict create]
    dict for {k v} $parameters {
        switch -nocase $k {
            wr - lr {dict set p [string tolower $k] [ics55::spice2um $v]}
            nf {dict set p nf [expr {int($v)}]}
            mr {}
            default {dict set p $k $v}
        }
    }
    return $p
}
proc ics55::var_dialog {dev parameters} {
    magic::add_entry wr "Gate width WR (um)" $parameters
    magic::add_entry lr "Gate length LR (um)" $parameters
    magic::add_entry nf "Fingers NF" $parameters
    magic::add_checkbox guard "Add pickup ring" $parameters
    magic::add_checkbox doports "Add ports (PLUS MINUS)" $parameters
}
proc ics55::var_check {dev parameters} {
    variable vardev
    array set d $vardev($dev)
    dict set parameters wr [up [max [dict get $parameters wr] 0.3]]
    dict set parameters lr [up [max [dict get $parameters lr] $d(lmin)]]
    dict set parameters nf [max [expr {int([dict get $parameters nf])}] 1]
    return $parameters
}
proc ics55::var_draw {dev parameters} {
    variable R
    variable Y
    variable vardev
    array set d $vardev($dev)
    reset
    set mv $d(mv)
    set wr [dict get $parameters wr]
    set lr [dict get $parameters lr]
    set nf [dict get $parameters nf]
    set guard [dict get $parameters guard]
    set doports [dict get $parameters doports]
    set gs [expr {$mv ? $R(ct_gate_s_mv) : $R(ct_gate_s)}]
    set sdo [expr {$gs + 0.09 + 0.03}]
    set sdi [expr {2 * $gs + 0.09}]
    set xs {}
    set x $sdo
    for {set i 0} {$i < $nf} {incr i} {
        lappend xs [list $x [expr {$x + $lr}]]
        set x [expr {$x + $lr + ($i < $nf - 1 ? $sdi : $sdo)}]
    }
    set X $x
    rectb nsd [list 0 0 $X $wr] aa
    set ext $R(po_ext)
    set ph 0.17
    set by1 [expr {$wr + $ext}]
    foreach ab $xs {
        lassign $ab a b
        rect poly $a [expr {-$ext}] $b [expr {$by1 + $ph}]
        # poly over nsd erases the active in Magic: put the channel back as a fet type (layout only)
        rect [expr {$mv ? "mvnfet" : "nfet"}] $a 0 $b $wr
    }
    set x0 [lindex $xs 0 0]
    set xl [lindex $xs end 1]
    set bar [list $x0 $by1 $xl [expr {$by1 + $ph}]]
    rectb poly $bar
    set en $R(ct_aa_enc2)
    set sd [list [list 0 $x0]]
    for {set i 0} {$i < $nf - 1} {incr i} {
        lappend sd [list [lindex $xs $i 1] [lindex $xs [expr {$i + 1}] 0]]
    }
    lappend sd [list $xl $X]
    set busy [expr {-$ext - 0.2}]
    set stripes {}
    foreach ab $sd {
        lassign $ab a b
        set cx1 [expr {$a == 0 ? $en : $a + $gs}]
        set cx2 [expr {$b == $X ? $X - $en : $b - $gs}]
        set cb [cuts nsc $cx1 $en $cx2 [expr {$wr - $en}]]
        if {$cb == {}} continue
        set mb [grow $cb $R(ct_m1_enc2)]
        rectb m1 [list [lindex $mb 0] $busy [lindex $mb 2] [lindex $mb 3]] m1
        lappend stripes $mb
    }
    set s0 [lindex $stripes 0 0]
    set s1 [lindex $stripes end 2]
    rectb m1 [list $s0 $busy $s1 [expr {$busy + 0.17}]] m1
    lassign $bar bx1 by1_ bx2 by2
    set pe [expr {$bx2 - $bx1 > 0.3 ? $R(ct_po_enc2) : $R(ct_po_enc)}]
    set cp [cuts pc [expr {$bx1 + $pe}] [expr {$by1_ + $R(ct_po_enc2)}] [expr {$bx2 - $pe}] [expr {$by2 - $R(ct_po_enc2)}]]
    set mp {}
    if {$cp != {}} {
        set mp [minarea [grow $cp $R(ct_m1_enc2)] $R(m1_a)]
        rectb m1 $mp m1
    }
    set impb [grow [list 0 [expr {-$ext}] $X $by2] 0.16]
    rectb nimp $impb
    rect varammk [expr {$x0 - 0.1}] -0.05 [expr {$xl + 0.1}] [expr {$wr + 0.05}]
    set nwb [grow [bb_union $impb [list 0 $busy $X [expr {$busy + 0.17}]]] [expr {$mv ? $R(nw_aa_enc_tg) : 0.2}]]
    rectb nwell $nwb
    if {$mv} {rectb tgox $nwb}
    if {$guard} {ring [grow $nwb $Y(pnp_col_s)] p $mv SUB $doports}
    if {$doports} {
        pin PLUS m1 $mp
        pin MINUS m1 [list $s0 $busy $s1 [expr {$busy + 0.17}]]
    }
    return
}

foreach dev [array names ics55::dio2dev] {
    proc ics55::${dev}_defaults {} "return \[ics55::dio2_defaults $dev\]"
    proc ics55::${dev}_convert {parameters} "return \[ics55::dio_convert \$parameters\]"
    foreach f {check draw} {
        proc ics55::${dev}_$f {parameters} "return \[ics55::dio2_$f $dev \$parameters\]"
    }
    proc ics55::${dev}_dialog {parameters} "return \[ics55::dio_dialog $dev \$parameters\]"
}
foreach dev [array names ics55::bjtdev] {
    proc ics55::${dev}_defaults {} "return \[ics55::bjt_defaults $dev\]"
    proc ics55::${dev}_convert {parameters} "return \$parameters"
    foreach f {check draw} {
        proc ics55::${dev}_$f {parameters} "return \[ics55::bjt_$f $dev \$parameters\]"
    }
    proc ics55::${dev}_dialog {parameters} {}
}
foreach dev [array names ics55::vardev] {
    proc ics55::${dev}_defaults {} "return \[ics55::var_defaults $dev\]"
    proc ics55::${dev}_convert {parameters} "return \[ics55::var_convert \$parameters\]"
    foreach f {dialog check draw} {
        proc ics55::${dev}_$f {parameters} "return \[ics55::var_$f $dev \$parameters\]"
    }
}
unset -nocomplain dev f

#-----------------------------------------------------------------------------
# RF devices (2026-12-10): RF MOS layout and a square spiral inductor (T4M2 + RDL).
# Adapted from ics55_rf_mos.py / ics55_ind.py of the icsprout55-pdk KLayout PCells by
# Yan Lu (Copyright 2026 Yan Lu, Apache License 2.0,
# http://www.apache.org/licenses/LICENSE-2.0; distributed "AS IS", WITHOUT WARRANTIES OR
# CONDITIONS OF ANY KIND). Modified: rewritten in the style of this file; the changes are
# listed in the KLayout port, libs.tech/klayout/python/ics55_pycell_lib/rf.py, whose
# procedures these are line by line (XOR identical; keep both in sync).
#   nm1p2_{svt,lvt,hvt}_rf, pm1p2_{svt,lvt,hvt}_rf: extract as the core MOS of the same name
#     with _lp (Magic, netgen, KLayout / Calibre LVS)
#   ind_tm2: layout only (no inductor device in this tech, the netgen setup or the vendor
#     LVS deck); the markers INDALL 302/12 and DMYBLK 359/12 are above GDS layer 255 and
#     are drawn by the KLayout PCell only.
#-----------------------------------------------------------------------------
namespace eval ics55 {
    variable rfmosdev
    array set rfmosdev {
        nm1p2_svt_rf nm1p2_svt_lp nm1p2_lvt_rf nm1p2_lvt_lp nm1p2_hvt_rf nm1p2_hvt_lp
        pm1p2_svt_rf pm1p2_svt_lp pm1p2_lvt_rf pm1p2_lvt_lp pm1p2_hvt_rf pm1p2_hvt_lp
    }
    # sd_in / sd_end: S/D between gates / outer S/D; m1_sd: M1 strap over a contact column;
    # via_y: AA edge to the via1 rows outside the AA; gbus_*: gate M1 bus (AA edge to bus,
    # height, past the outer cuts); rail_h: M2 S / D rail height
    variable F
    array set F {sd_in 0.30 sd_end 0.24 m1_sd 0.20 via_y 0.135 gbus_y 0.50 gbus_h 0.22
                 gbus_enc 0.06 rail_h 0.20}
    # inductor: RV_W_1 / RV_S_1 / RV_EN_*, transition pads (two RVs: RV_R_1), pad gap, inner
    # hole, shield margin, stripe end to the quadrant diagonal (x space), PSUB and marker
    # margins, T4M2_W_1 / T4M2_S_2
    variable K
    array set K {rv 3.0 rv_s 3.0 rv_enc 1.5 pad_l 12.0 pad_w 6.0 pad_gap 2.5 hole 25.0
                 pgs_m 4.0 pgs_g 0.5 psub_m 1.0 mark_m 8.0 w_min 0.4 w_max 20.0 s_min 0.5}
}

# x rounded up to a multiple of g
proc ics55::upg {x g} {
    return [format %.3f [expr {ceil($x / $g - 1e-6) * $g}]]
}

proc ics55::rfmos_defaults {dev} {
    variable rfmosdev
    variable mosdev
    array set d $mosdev($rfmosdev($dev))
    return [list w $d(wmin) l $d(lmin) nf 1 gc top sdswap 0 guard 1 doports 0 class mosfet]
}
proc ics55::rfmos_dialog {dev parameters} {
    magic::add_entry w "Total width W (um)" $parameters
    magic::add_entry l "Length L (um)" $parameters
    magic::add_entry nf "Fingers nf" $parameters
    magic::add_selectlist gc "Gate contacts" {top both} $parameters top
    magic::add_checkbox sdswap "Drain on the leftmost diffusion" $parameters
    magic::add_checkbox guard "Add pickup ring (bulk)" $parameters
    magic::add_checkbox doports "Add ports (D G S B)" $parameters
}
proc ics55::rfmos_check {dev parameters} {
    variable rfmosdev
    variable mosdev
    array set d $mosdev($rfmosdev($dev))
    set nf [expr {min(max(1, int([dict get $parameters nf])), 128)}]
    set l [up [expr {min(max(double([dict get $parameters l]), $d(lmin)), 100.0)}]]
    set fw [dn [expr {double([dict get $parameters w]) / $nf}]]
    if {$fw < $d(wmin)} {set fw $d(wmin)}
    dict set parameters l $l
    dict set parameters w [format %.3f [expr {$fw * $nf}]]
    dict set parameters nf $nf
    if {[lsearch {top both} [dict get $parameters gc]] < 0} {dict set parameters gc top}
    return $parameters
}
proc ics55::rfmos_draw {dev parameters} {
    variable R
    variable F
    variable rfmosdev
    variable mosdev
    array set d $mosdev($rfmosdev($dev))
    reset
    set l [dict get $parameters l]
    set nf [dict get $parameters nf]
    set fw [dn [expr {[dict get $parameters w] / double($nf)}]]
    set both [expr {[dict get $parameters gc] == "both"}]
    set swap [dict get $parameters sdswap]
    set guard [dict get $parameters guard]
    set doports [dict get $parameters doports]
    if {$d(pol) == "n"} {
        set diff ndiff; set dct ndc; set imp nimp
    } else {
        set diff pdiff; set dct pdc; set imp pimp
    }
    set c $R(ct)
    set sdi $F(sd_in)
    set sde $F(sd_end)
    set pitch [expr {$l + $sdi}]
    set aax2 [expr {2 * $sde + $nf * $l + ($nf - 1) * $sdi}]
    rect $diff 0 0 $aax2 $fw aa
    set hw [expr {max($l, $c + 2 * $R(ct_po_enc))}]
    set hh [expr {$c + 2 * $R(ct_po_enc2)}]
    set ho [expr {$F(gbus_y) + ($F(gbus_h) - $hh) / 2.0}]
    set ybot [expr {$both ? -($ho + $hh) : -$R(po_ext)}]
    set gct {}
    set gcb {}
    for {set i 0} {$i < $nf} {incr i} {
        set gx1 [expr {$sde + $i * $pitch}]
        set gx2 [expr {$gx1 + $l}]
        rect poly $gx1 $ybot $gx2 [expr {$fw + $ho + $hh}] poly
        rect $d(gate) $gx1 0 $gx2 $fw
        set gm [expr {($gx1 + $gx2) / 2.0}]
        set hx1 [dn [expr {$gm - $hw / 2.0}]]
        set cx1 [dn [expr {$gm - $c / 2.0}]]
        rect poly $hx1 [expr {$fw + $ho}] [expr {$hx1 + $hw}] [expr {$fw + $ho + $hh}] poly
        lappend gct [list $cx1 [expr {$fw + $ho + $R(ct_po_enc2)}]]
        if {$both} {
            rect poly $hx1 [expr {-$ho - $hh}] [expr {$hx1 + $hw}] [expr {-$ho}] poly
            lappend gcb [list $cx1 [expr {-$ho - $hh + $R(ct_po_enc2)}]]
        }
    }
    set gbars {}
    foreach cs [list $gct $gcb] by1 [list [expr {$fw + $F(gbus_y)}] [expr {-$F(gbus_y) - $F(gbus_h)}]] {
        if {$cs == {}} continue
        set gb [list [expr {[lindex $cs 0 0] - $F(gbus_enc)}] $by1 \
                    [expr {[lindex $cs end 0] + $c + $F(gbus_enc)}] [expr {$by1 + $F(gbus_h)}]]
        set gb [minarea $gb $R(m1_a) x]
        rectb m1 $gb m1
        lappend gbars $gb
        foreach xy $cs {
            lassign $xy x y
            rect pc $x $y [expr {$x + $c}] [expr {$y + $c}]
        }
    }
    # S/D contact columns, M1 straps to the via rows
    set ny [max 1 [ncuts [expr {$fw - 2 * $R(ct_aa_enc)}] $c $R(ct_s)]]
    set span [expr {$ny * $c + ($ny - 1) * $R(ct_s)}]
    set cy0 [dn [expr {($fw - $span) / 2.0}]]
    set e [expr {($F(m1_sd) - $c) / 2.0}]
    set ev [expr {($F(rail_h) - $R(v_w)) / 2.0}]
    set vys [expr {-$F(via_y) - $R(v_w)}]
    set vyd [expr {$fw + $F(via_y)}]
    set cols(S) {}
    set cols(D) {}
    set dcuts {}
    for {set k 0} {$k <= $nf} {incr k} {
        if {$k == 0} {
            set xc [expr {$sde / 2.0}]
        } elseif {$k == $nf} {
            set xc [expr {$aax2 - $sde / 2.0}]
        } else {
            set xc [expr {$sde + $k * $pitch - $sdi / 2.0}]
        }
        set cx [dn [expr {$xc - $c / 2.0}]]
        set net [expr {(($k % 2 == 0) != ($swap != 0)) ? "S" : "D"}]
        set sy1 [expr {$cy0 - $R(ct_m1_enc2)}]
        set sy2 [expr {$cy0 + $span + $R(ct_m1_enc2)}]
        if {$net == "S"} {
            set vy $vys
            set sy1 [expr {$vy - $e}]
        } else {
            set vy $vyd
            set sy2 [expr {$vy + $R(v_w) + $e}]
        }
        rect m1 [expr {$cx - $e}] $sy1 [expr {$cx + $c + $e}] $sy2 m1
        rect via1 $cx $vy [expr {$cx + $R(v_w)}] [expr {$vy + $R(v_w)}]
        lappend cols($net) $cx
        for {set j 0} {$j < $ny} {incr j} {
            lappend dcuts [list $cx [expr {$cy0 + $j * ($c + $R(ct_s))}]]
        }
    }
    foreach net {S D} vy [list $vys $vyd] {
        set xs $cols($net)
        set rb [list [expr {[lindex $xs 0] - $e}] [expr {$vy - $ev}] \
                    [expr {[lindex $xs end] + $c + $e}] [expr {$vy + $R(v_w) + $ev}]]
        set rb [minarea $rb $R(m2_a) x]
        rectb m2 $rb m2
        set rails($net) $rb
    }
    foreach xy $dcuts {
        lassign $xy x y
        rect $dct $x $y [expr {$x + $c}] [expr {$y + $c}]
    }
    set aab [list 0 0 $aax2 $fw]
    set exs [expr {max($R(imp_aa_enc), $R(imp_gate_sd) - $sde)}]
    set impb [bb_union [grow $aab $exs $R(imp_gate_po)] [grow [bb_get poly] $R(imp_po_enc)]]
    lassign $impb a b cc dd
    set impb [list [dn $a] [dn $b] [up $cc] [up $dd]]
    rectb $imp $impb imp
    foreach vt $d(vt) {rectb $vt $impb}
    set inner [bb_union $impb [grow [bb_get m1] $R(ring_m1_s)] [grow [bb_get m2] 0]]
    set inner [grow $inner $R(imp_tap_s)]
    set outer $impb
    if {$guard} {
        set outer [ring $inner [expr {$d(pol) == "n" ? "p" : "n"}] 0 B $doports]
    }
    if {$d(pol) == "p"} {
        lassign [bb_union [grow $aab $R(nw_aa_enc)] [grow $outer $R(nw_aa_enc)]] a b cc dd
        rectb nwell [list [dn $a] [dn $b] [up $cc] [up $dd]]
    }
    if {$doports} {
        pin G m1 [lindex $gbars 0]
        pin S m2 $rails(S)
        pin D m2 $rails(D)
    }
    return
}

proc ics55::ind_defaults {dev} {
    return {nt 2.0 dout 0.0 w 4.0 s 2.0 pgs 1 pgsw 1.0 pgss 1.0 doports 0 class inductor}
}
proc ics55::ind_dialog {dev parameters} {
    magic::add_entry nt "Turns (quarter steps, 2 .. 8)" $parameters
    magic::add_entry dout "Outer size (um, 0 = smallest)" $parameters
    magic::add_entry w "T4M2 trace width (um)" $parameters
    magic::add_entry s "T4M2 turn space (um)" $parameters
    magic::add_checkbox pgs "Patterned ground shield (P+ AA, ring = B)" $parameters
    magic::add_entry pgsw "Shield stripe width (um)" $parameters
    magic::add_entry pgss "Shield stripe space (um)" $parameters
    magic::add_checkbox doports "Add ports (PLUS MINUS B)" $parameters
}
proc ics55::ind_check {dev parameters} {
    variable K
    set n [expr {int(floor(double([dict get $parameters nt]) * 4 + 0.5))}]
    set n [expr {min(max($n, 8), 32)}]
    set w [upg [expr {min(max(double([dict get $parameters w]), $K(w_min)), $K(w_max))}] 0.01]
    set s [upg [expr {max(double([dict get $parameters s]), $K(s_min))}] 0.01]
    if {int(floor(($w + $s) / 0.01 + 0.5)) % 2} {set s [format %.3f [expr {$s + 0.01}]]}
    set nt [expr {$n / 4.0}]
    set dmin [expr {2 * ($nt * ($w + $s) + $w + $K(hole))}]
    dict set parameters nt $nt
    dict set parameters w $w
    dict set parameters s $s
    dict set parameters dout [upg [expr {max(double([dict get $parameters dout]), $dmin)}] 0.02]
    dict set parameters pgs [expr {int([dict get $parameters pgs])}]
    dict set parameters pgsw [upg [expr {max(double([dict get $parameters pgsw]), 0.3)}] 0.01]
    dict set parameters pgss [upg [expr {max(double([dict get $parameters pgss]), 0.3)}] 0.01]
    return $parameters
}
proc ics55::ind_draw {dev parameters} {
    variable R
    variable K
    reset
    set w [dict get $parameters w]
    set s [dict get $parameters s]
    set H [expr {[dict get $parameters dout] / 2.0}]
    set pt [expr {$w + $s}]
    set n [expr {int(floor([dict get $parameters nt] * 4 + 0.5))}]
    set hw [expr {$w / 2.0}]
    set h0 [expr {$H - $hw}]
    set d {}
    for {set i 0} {$i <= $n} {incr i} {lappend d [expr {$h0 - $i * $pt / 4.0}]}
    set pts [list [list [lindex $d 0] 0.0]]
    for {set i 0} {$i < $n} {incr i} {
        set a [lindex $d $i]
        set b [lindex $d [expr {$i + 1}]]
        switch [expr {$i % 4}] {
            0 {lappend pts [list $a $b]}
            1 {lappend pts [list [expr {-$b}] $a]}
            2 {lappend pts [list [expr {-$a}] [expr {-$b}]]}
            3 {lappend pts [list $b [expr {-$a}]]}
        }
    }
    for {set i 0} {$i < $n} {incr i} {
        lassign [lindex $pts $i] ax ay
        lassign [lindex $pts [expr {$i + 1}]] bx by
        rect m6 [expr {min($ax, $bx) - $hw}] [expr {min($ay, $by) - $hw}] \
                [expr {max($ax, $bx) + $hw}] [expr {max($ay, $by) + $hw}]
    }
    set pl $K(pad_l)
    set pw $K(pad_w)
    set po [expr {$H + $K(pad_gap)}]
    # terminal A
    set pwa [expr {max($pw, $w)}]
    rect m6 $h0 [expr {-$hw}] $po $hw
    set pada [list $po [expr {-$pwa / 2.0}] [expr {$po + $pl}] [expr {$pwa / 2.0}]]
    rectb m6 $pada
    # terminal B: u = direction of the last leg, v = its outward normal (exit side)
    set k [expr {($n - 1) % 4}]
    lassign [lindex {{0 1} {-1 0} {0 -1} {1 0}} $k] U0 U1
    lassign [lindex {{1 0} {0 1} {-1 0} {0 -1}} $k] V0 V1
    lassign [lindex $pts end] ex ey
    set eu [expr {$ex * $U0 + $ey * $U1}]
    set ev [expr {$ex * $V0 + $ey * $V1}]
    set tu [expr {$eu + $hw - $pl / 2.0}]
    set tv [expr {$ev + $hw - $pw / 2.0}]
    set bv [expr {$po + $pl / 2.0}]
    set ro [expr {($K(rv_s) + $K(rv)) / 2.0}]
    set uv [list $U0 $U1 $V0 $V1]
    set tap [ics55::uvbox $uv $tu $tv [expr {$pl / 2.0}] [expr {$pw / 2.0}]]
    set padb [ics55::uvbox $uv $tu $bv [expr {$pw / 2.0}] [expr {$pl / 2.0}]]
    set over [ics55::uvbox $uv $tu [expr {($tv + $bv) / 2.0}] [expr {$pw / 2.0}] [expr {($bv - $tv) / 2.0}]]
    rectb m6 $tap
    rectb m6 $padb
    rectb m7 $tap
    rectb m7 $over
    rectb m7 $padb
    set hr [expr {$K(rv) / 2.0}]
    foreach {cu cv} [list [expr {$tu - $ro}] $tv [expr {$tu + $ro}] $tv $tu [expr {$bv - $ro}] $tu [expr {$bv + $ro}]] {
        rectb via6 [ics55::uvbox $uv $cu $cv $hr $hr]
    }
    # patterned ground shield
    if {[dict get $parameters pgs]} {
        set sh [expr {$H + $K(pgs_m)}]
        set sw [dict get $parameters pgsw]
        set ss [dict get $parameters pgss]
        set sp [expr {$sw + $ss}]
        set g [expr {$ss * $K(pgs_g)}]
        set m [expr {int(floor(($sh - $sw / 2.0) / $sp + 1e-9))}]
        for {set j [expr {-$m}]} {$j <= $m} {incr j} {
            set c0 [expr {$j * $sp}]
            set x0 [expr {abs($c0) + $sw / 2.0 + $g}]
            if {$x0 > $sh - $sw} continue
            set a [expr {$c0 - $sw / 2.0}]
            set b [expr {$c0 + $sw / 2.0}]
            rect psd $x0 $a $sh $b
            rect psd [expr {-$sh}] $a [expr {-$x0}] $b
            rect psd $a $x0 $b $sh
            rect psd $a [expr {-$sh}] $b [expr {-$x0}]
        }
        set ie $R(imp_tap_enc)
        rect pimp [expr {-$sh - $ie}] [expr {-$sh - $ie}] [expr {$sh + $ie}] [expr {$sh + $ie}]
        set outer [ring [list [expr {-$sh}] [expr {-$sh}] $sh $sh] p 0 B [dict get $parameters doports]]
        rectb psubmk [grow $outer $K(psub_m)]
    }
    # INDALL / DMYBLK (302/12, 359/12): KLayout PCell only (above GDS layer 255)
    if {[dict get $parameters doports]} {
        pin PLUS m6 $pada
        pin MINUS m6 $padb
    }
    return
}
# box centred at cu * u + cv * v with half sizes hu (along u) and hv (along v); uv = {u0 u1 v0 v1}
proc ics55::uvbox {uv cu cv hu hv} {
    lassign $uv U0 U1 V0 V1
    set x [expr {$cu * $U0 + $cv * $V0}]
    set y [expr {$cu * $U1 + $cv * $V1}]
    set hx [expr {abs($U0) * $hu + abs($V0) * $hv}]
    set hy [expr {abs($U1) * $hu + abs($V1) * $hv}]
    return [list [expr {$x - $hx}] [expr {$y - $hy}] [expr {$x + $hx}] [expr {$y + $hy}]]
}

foreach dev [array names ics55::rfmosdev] {
    proc ics55::${dev}_defaults {} "return \[ics55::rfmos_defaults $dev\]"
    proc ics55::${dev}_convert {parameters} "return \[ics55::mos_convert \$parameters\]"
    foreach f {dialog check draw} {
        proc ics55::${dev}_$f {parameters} "return \[ics55::rfmos_$f $dev \$parameters\]"
    }
}
foreach dev {ind_tm2} {
    proc ics55::${dev}_defaults {} "return \[ics55::ind_defaults $dev\]"
    proc ics55::${dev}_convert {parameters} "return \$parameters"
    foreach f {dialog check draw} {
        proc ics55::${dev}_$f {parameters} "return \[ics55::ind_$f $dev \$parameters\]"
    }
}
unset -nocomplain dev f

#-----------------------------------------------------------------------------
# Batch helpers
#-----------------------------------------------------------------------------

# parameters of a device: defaults, overridden by args, checked
proc ics55::params {dev args} {
    set p [dict merge [ics55::${dev}_defaults] $args]
    return [ics55::${dev}_check $p]
}

# draw the device into the edit cell
proc ics55::draw {dev args} {
    ics55::${dev}_draw [ics55::params $dev {*}$args]
}

# magic::gencell for batch use: device cell <dev>_<hash> (same properties as a gencell, so
# the GUI can edit it later) placed at the origin of the edit cell as instance inst.
proc ics55::gencell {dev {inst {}} args} {
    set p [ics55::params $dev {*}$args]
    set parent [cellname list self]
    set gname ${dev}_[magic::get_gencell_hash $p]
    if {[cellname list exists $gname] == 0} {
        suspendall
        load $gname
        ics55::${dev}_draw $p
        property library ics55
        property gencell $dev
        property parameters $p
        load $parent
        resumeall
    }
    box values 0 0 0 0
    set i [getcell $gname]
    if {$inst != {}} {
        select cell $i
        identify $inst
        set i $inst
    }
    return $i
}

#-----------------------------------------------------------------------------
# gencell entry points ics55::<device>_{defaults,convert,dialog,check,draw}
#-----------------------------------------------------------------------------

foreach dev [array names ics55::mosdev] {
    foreach {f a} {defaults {} convert parameters dialog parameters check parameters draw parameters} {
        if {$f == "defaults"} {
            proc ics55::${dev}_defaults {} "return \[ics55::mos_defaults $dev\]"
        } elseif {$f == "convert"} {
            proc ics55::${dev}_convert {parameters} "return \[ics55::mos_convert \$parameters\]"
        } else {
            proc ics55::${dev}_$f {parameters} "return \[ics55::mos_$f $dev \$parameters\]"
        }
    }
}
foreach dev [array names ics55::diodev] {
    proc ics55::${dev}_defaults {} "return \[ics55::dio_defaults $dev\]"
    proc ics55::${dev}_convert {parameters} "return \[ics55::dio_convert \$parameters\]"
    foreach f {dialog check draw} {
        proc ics55::${dev}_$f {parameters} "return \[ics55::dio_$f $dev \$parameters\]"
    }
}
foreach dev [array names ics55::resdev] {
    proc ics55::${dev}_defaults {} "return \[ics55::res_defaults $dev\]"
    proc ics55::${dev}_convert {parameters} "return \[ics55::res_convert \$parameters\]"
    foreach f {dialog check draw} {
        proc ics55::${dev}_$f {parameters} "return \[ics55::res_$f $dev \$parameters\]"
    }
}
foreach dev [array names ics55::mresdev] {
    proc ics55::${dev}_defaults {} "return \[ics55::mres_defaults $dev\]"
    proc ics55::${dev}_convert {parameters} "return \[ics55::res_convert \$parameters\]"
    foreach f {dialog check draw} {
        proc ics55::${dev}_$f {parameters} "return \[ics55::mres_$f $dev \$parameters\]"
    }
}
foreach dev {ptap ntap pguard nguard} {
    proc ics55::${dev}_defaults {} "return \[ics55::tap_defaults $dev\]"
    proc ics55::${dev}_convert {parameters} "return \[ics55::tap_convert \$parameters\]"
    foreach f {dialog check draw} {
        proc ics55::${dev}_$f {parameters} "return \[ics55::tap_$f $dev \$parameters\]"
    }
}
unset -nocomplain dev f a
