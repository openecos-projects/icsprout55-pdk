# ICS55 analog design and RC extraction

The ICS55 v2 tree includes data from the 55LLULP1225 v1.11 kit
(1P6M, 5Ic, 1T4Mc, RDL1). The
[kit release notes](ICsprout55_1225_v1p11_Release_Notes.txt) list the
original package paths and tool versions. Run `make unzip` from the repository
root to install these three archives alongside the standard-cell and IO views.
The paths below are relative to that root.

| Release archive | Installation directory | Contents |
| --- | --- | --- |
| `v2-virtuoso.tar.bz2` | `virtuoso/` | Device library, startup files and three links to technology files |
| `v2-xrc.tar.bz2` | `pv/XRC/` | Extraction rules and cell lists for five corners |
| `v2-nxtgrd.tar.bz2` | `techfile/nxtgrd/` | StarRC grids for the same corners |

The [archive checksums](../sha256/release-assets.sha256) cover all ten
default downloads. The [analog file list](../sha256/release-analog-files.sha256)
covers 1,955 installed files. The installer also checks the three link targets.

## Analog library

With `CDSHOME` set, start the design environment from `virtuoso/` to load
`cds.lib`. Its `DEFINE icsprout55 .` entry maps the existing logical library
name to this directory. The device directories sit next to `libInit.il`.
For example, look for the 1.2 V SVT symbols under `nm1p2_svt_lp/symbol/`
and `pm1p2_svt_lp/symbol/`.

The startup script reads the [device models](../model/README.md#bsim4)
from `../model/`. The three relative links point to `display.drf`,
`techfile.tf` and `icsprout55.layermap` in [techfile](../techfile/).
Keep these sibling directories together when moving the installation.

If you have the older nested layout, run `make unzip` to upgrade. The
installer checks the old directory against the release archive before
replacing it. If you added cells or edited any files, move the old
directory aside, rerun the installation and bring back your changes.

The [Calibre view map](../pv/LVS/calview.cellmap) covers more devices than
this library contains. Of 95 distinct `icsprout55` symbol targets, 74 exist,
including both SVT devices. Check the target view before importing a netlist.

## Verification settings

Use working copies of the [DRC](../pv/DRC/) and [LVS](../pv/LVS/) decks.
The 1225 kit and the 1233 OS decks at `525ac37` differ in four settings
after excluding comments and trailing whitespace. The antenna instructions
and the contents of [subckt.sp](../pv/LVS/subckt.sp) match.

| Deck | Setting | 1233 OS | 1225 v1.11 |
| --- | --- | --- | --- |
| DRC | `IO` | `1833` | `1825` |
| LVS | `IO` | `TGOX_33` | `TGOX_25` |
| LVS | `NWELL_NOT_TO_POWER_CHECK` | `TRUE` | `FALSE` |
| LVS | `PWELL_NOT_TO_GROUND_CHECK` | `TRUE` | `FALSE` |

Choose the IO option for your devices. The last two 1225 defaults disable
well connectivity checks. Review them independently before changing them.
This comparison covers the source files only. No signoff run was performed.

## RC extraction

Select the same corner for all inputs. The available names are `TYP`,
`Cbest`, `Cworst`, `RCbest` and `RCworst`. The new ICT, MIPT and NXTGRD
files use `ICsprout55_<corner>.<extension>` and retain their original
embedded process names.

| Input | Location |
| --- | --- |
| Calibre xRC rules and cell lists | `pv/XRC/`, one directory per corner |
| xRC process files | [techfile/mipt](../techfile/mipt/) |
| StarRC grids | `techfile/nxtgrd/` |
| CCI commands and transistor mapping | [pv/CCI](../pv/CCI/) |
| Interconnect descriptions | [techfile/ict](../techfile/ict/) and [techfile/itf](../techfile/itf/) |

The [xRC](quick-start_on_ICsprout_calibrexrc.pdf) and
[CCI](quick-start_on_ICsprout_CCIStarRC.pdf) guides illustrate a 1P7M stack.
Use the 1P6M settings for this kit. In your working LVS deck, enable
`RC_EXTRACT` and set `RC_EXTRACT_FLOW` to `XRC` or `CCI`.

For xRC, use `rules.C`, `rules.R`, `rules.S`, `hcell_list` and `xcell_list`
from the same corner directory. For CCI, prepare a TYP working directory
from the repository root with the following commands.

```sh
work=$(mktemp -d) || exit 1
cp pv/CCI/* pv/LVS/subckt.sp "$work/"
cp pv/LVS/ICsprout_CalLVS_55LLULP1233_REV1_0_OS.lvs "$work/ICsprout_CalLVS.lvs"
ln -s "$PWD/techfile/nxtgrd/ICsprout55_TYP.nxtgrd" "$work/"
cd "$work" || exit 1
```

Edit the copied LVS settings, GDS and CDL paths, top cell and supply names.
Replace `pcell_name` in both `CCI_cmd` and `query_cmd` before running the
flow. The CCI template uses `ICsprout55_tran.map`. The existing
`techfile/itf/ICsprout55_lefdef.map` is for LEF/DEF inputs.

## IP documentation

The repository includes the STD_0818 [user guide](../IP/STD_cell/doc/ICsprout55_userguide.pdf)
and [release notes](../IP/STD_cell/doc/ICsprout55_release_note.pdf), and the
IO_0901 [GPIO](../IP/IO/doc/ICsprout_CMOS055_GPIO_Libray_ReleaseNote_v1.1a.pdf)
and [pad](../IP/IO/doc/ICsprout_CMOS055_PAD_Libray_ReleaseNote_v1.1a.pdf)
release notes. Run `make docs` for the [65 optional manuals](ip-manuals.md).
