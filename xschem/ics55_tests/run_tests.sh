#!/bin/sh
# Netlist every ICS55 xschem test bench with xschem (batch, no X) and simulate it with ngspice;
# tb_mos_iv and tb_inv_stdcell at the corners tt ff ss fs sf. Prints the RESULT lines of the
# benches and checks them against the windows below; exit 1 if one is outside or missing.
#
#   ./run_tests.sh [work directory]          (default ./simulations_tests)
#
# Needs xschem and ngspice (the asic-all container has both) and the installed PDK
# (install.sh: the standard cell symbols / netlists in libs.ref).
set -e
here=$(cd "$(dirname "$0")" && pwd)
rc=$here/../xschemrc
work=${1:-$PWD/simulations_tests}
mkdir -p "$work"
work=$(cd "$work" && pwd)
cd "$work"

# test bench / corner / result: lower and upper limit (sanity windows around the tt values)
limits='
tb_mos_iv       tt idsat_n_uA_um   450   650
tb_mos_iv       tt idsat_p_uA_um   230   360
tb_mos_iv       ff idsat_n_uA_um   tt+   900
tb_mos_iv       ss idsat_n_uA_um   300   tt-
tb_mos_iv       ff idsat_p_uA_um   tt+   500
tb_mos_iv       ss idsat_p_uA_um   150   tt-
tb_mos_iv       fs idsat_n_uA_um   tt+   900
tb_mos_iv       fs idsat_p_uA_um   150   tt-
tb_mos_iv       sf idsat_n_uA_um   300   tt-
tb_mos_iv       sf idsat_p_uA_um   tt+   500
tb_mos_iv       tt ioff_n_pA_um    1     5000
tb_mos_iv       tt ioff_p_pA_um    1     5000
tb_inv_stdcell  tt vm_V            0.45  0.75
tb_inv_stdcell  tt gain_min        -50   -3
tb_inv_stdcell  tt tphl_ps         3     60
tb_inv_stdcell  tt tplh_ps         3     60
tb_inv_stdcell  ss tphl_ps         tt+   100
tb_inv_stdcell  ff tphl_ps         1     tt-
tb_diode        tt i_np_0v6_uA     0.01  10
tb_diode        tt i_pp_0v6_uA     0.01  10
tb_res          tt R_re_npo_2t_ohm      80    140
tb_res          tt R_re_ppo_sab_2t_ohm  5000  10000
tb_res          tt R_re_hrpo_2t_ohm     7000  13000
tb_res          tt R_re_ndif_sab_2t_ohm 800   1600
tb_res          tt R_re_nwsti_2t_ohm    4000  9000
tb_res          tt R_re_m1_2t_ohm       40    90
tb_mom_ac       tt c_1MHz_fF       60    110
tb_io_out       tt tr_ns           0.3   10
tb_io_out       tt tf_ns           0.3   10
tb_inv_mos      tt vm_V            0.45  0.75
tb_inv_mos      tt tphl_ps         2     60
tb_inv_mos      tt tplh_ps         2     60
'

: > results.txt
for tb in tb_mos_iv tb_inv_stdcell tb_diode tb_res tb_mom_ac tb_io_out tb_inv_mos; do
  case $tb in
    tb_mos_iv|tb_inv_stdcell) corners="tt ff ss fs sf" ;;
    *) corners=tt ;;
  esac
  for c in $corners; do
    name=${tb}_$c
    # the corner is an attribute of the CORNER symbol: a copy of the bench with it changed
    sed "s/^corner=tt$/corner=$c/; s/ corner=tt / corner=$c /" "$here/$tb.sch" > "$name.sch"
    xschem -n -s -q -x --no_x --rcfile "$rc" -o "$work" "$name.sch" > "$name.xschem.log" 2>&1 || true
    if [ ! -s "$name.spice" ]; then
      echo "$tb $c NETLIST_FAILED" >> results.txt
      continue
    fi
    ngspice -D ngbehavior=hsa -b "$name.spice" > "$name.log" 2> "$name.err" || true
    grep '^RESULT' "$name.log" | while read -r _ key val; do
      echo "$tb $c $key $val" >> results.txt
    done
  done
done

status=0
echo "$limits" | while read -r tb c key lo hi; do
  [ -z "$tb" ] && continue
  val=$(awk -v t="$tb" -v c="$c" -v k="$key" '$1==t && $2==c && $3==k {print $4}' results.txt)
  ref=$(awk -v t="$tb" -v k="$key" '$1==t && $2=="tt" && $3==k {print $4}' results.txt)
  case $lo in tt+) lo=$ref ;; esac
  case $hi in tt-) hi=$ref ;; esac
  if [ -z "$val" ]; then
    echo "FAIL $tb $c $key: no result"; echo 1 > status.txt
  elif awk -v v="$val" -v lo="$lo" -v hi="$hi" 'BEGIN {exit !(v+0 >= lo+0 && v+0 <= hi+0)}'; then
    printf 'ok   %-15s %-3s %-22s %-12s [%s, %s]\n' "$tb" "$c" "$key" "$val" "$lo" "$hi"
  else
    printf 'FAIL %-15s %-3s %-22s %-12s [%s, %s]\n' "$tb" "$c" "$key" "$val" "$lo" "$hi"; echo 1 > status.txt
  fi
done
grep NETLIST_FAILED results.txt && echo 1 > status.txt
if [ -f status.txt ]; then status=1; rm -f status.txt; fi
echo "all results: $work/results.txt"
exit $status
