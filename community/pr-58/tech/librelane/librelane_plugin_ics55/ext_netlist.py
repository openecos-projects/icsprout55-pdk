#!/usr/bin/env python3
"""Post-processing of a Magic extracted SPICE netlist for netgen (step ICS55.SpiceExtraction).

Usage:
  ext_netlist.py <in.spice> <out.spice> [--tie VNW=VDD,VPW=VSS] [--no-reduce]

* --tie: well / substrate pins of the cells tied to a rail, as the netgen reference netlists
  are made (hacking/magic/lvs_netlist.py --tie-pins): in every subcircuit that has the pin it
  is renamed to the rail (and dropped from the pin list if the rail is a pin already), and the
  instances of that subcircuit lose the matching connection. The 9-track cells carry the well
  bias pins VNW / VPW; the netgen reference views do not, so a GDS extraction (where Magic
  sees the well labels) needs this to match them. The wells themselves are then not compared
  (KLayout LVS does).
* split gate reduction (reduce_split_gates.py, Calibre LVS REDUCE SPLIT GATES YES): the
  reference views are reduced as well.
"""

import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reduce_split_gates  # noqa: E402


def _nets(tokens):
    """(nets incl. the subckt / model name, index of the first parameter)"""
    for i, t in enumerate(tokens[1:], 1):
        if '=' in t:
            return tokens[1:i], i
    return tokens[1:], len(tokens)


def tie_ports(lines, ties):
    """lines: logical lines (no continuations). Returns (new lines, number of subckts)."""
    if not ties:
        return lines, 0
    keep = {}      # subckt -> list of kept port positions
    rename = {}    # subckt -> {net: rail}
    header = {}    # line index -> new header
    for i, line in enumerate(lines):
        m = re.match(r'\s*\.subckt\s+(\S+)\s*(.*)', line, re.I)
        if not m:
            continue
        name, rest = m.group(1), m.group(2).split()
        ports = [p for p in rest if '=' not in p]
        params = [p for p in rest if '=' in p]
        hit = {p: ties[p] for p in ports if p in ties}
        if not hit:
            continue
        kept, seen, newports = [], set(), []
        for k, p in enumerate(ports):
            q = hit.get(p, p)
            if q in seen:
                continue
            seen.add(q)
            kept.append(k)
            newports.append(q)
        keep[name.upper()] = kept
        rename[name.upper()] = hit
        header[i] = '.subckt %s %s\n' % (name, ' '.join(newports + params))
    out, cur = [], None
    for i, line in enumerate(lines):
        if i in header:
            cur = re.match(r'\s*\.subckt\s+(\S+)', line, re.I).group(1).upper()
            out.append(header[i])
            continue
        if re.match(r'\s*\.ends', line, re.I):
            cur = None
            out.append(line)
            continue
        t = line.split()
        if not t or t[0][0] in '*.+':
            out.append(line)
            continue
        changed = False
        if cur in rename:
            t = [rename[cur].get(x, x) for x in t]
            changed = True
        if t[0][0] in 'Xx':
            nets, pi = _nets(t)
            if nets and nets[-1].upper() in keep:
                conn = nets[:-1]
                sel = [conn[k] for k in keep[nets[-1].upper()] if k < len(conn)]
                t = [t[0]] + sel + [nets[-1]] + t[pi:]
                changed = True
        out.append(' '.join(t) + '\n' if changed else line)
    return out, len(keep)


def process(src, dst, ties=None, reduce=True):
    """Returns (subckts with tied pins, merged split stacks)."""
    lines = reduce_split_gates.join_lines(open(src, encoding='latin-1').readlines())
    lines, ntie = tie_ports(lines, ties or {})
    nred = 0
    if reduce:
        lines, nred = reduce_split_gates.reduce_text(lines)
    with open(dst, 'w') as f:
        f.writelines(lines)
    return ntie, nred


def parse_ties(text):
    out = {}
    for item in re.split(r'[,\s]+', text or ''):
        if item:
            a, b = item.split('=', 1)
            out[a] = b
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('inp')
    ap.add_argument('out')
    ap.add_argument('--tie', default='')
    ap.add_argument('--no-reduce', action='store_true')
    a = ap.parse_args()
    ntie, nred = process(a.inp, a.out, parse_ties(a.tie), not a.no_reduce)
    print('ext_netlist: tied pins in %d subcircuits, merged %d split stacks' % (ntie, nred), file=sys.stderr)


if __name__ == '__main__':
    main()
