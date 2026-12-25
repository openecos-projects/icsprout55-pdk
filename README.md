# ICsprout55 Open Source PDK

**ICS55 v2** is a process design kit for ICsprout's 55 nm CMOS process. It
includes 9-track standard cells, GPIO and pad libraries, device models,
parameterized cells, and data for physical verification and RC extraction.

> [!WARNING]
> **Preview release.** ICS55 is intended for education, academic research and
> small-batch test tapeouts. **Commercial mass-production tapeouts are prohibited.**
> See [Verification status](#verification-status) before starting a design.

[Getting started](#getting-started) · [PDK contents](#pdk-contents) · [IP libraries](#ip-libraries) · [Documentation](#documentation)

## Technology specifications

| Feature | ICS55 v2 |
| --- | --- |
| Process and interconnect | 55 nm CMOS, 1P6M (one polysilicon layer and six metal layers), RDL1 |
| Standard cells | 9T HVT, LVT and SVT, with 16 process, voltage and temperature (PVT) corners per family |
| Timing libraries | NLDM and optional CCS for standard cells, NLDM for GPIO |
| Device models | MOSFETs (including 1.2 V HVT [BSIM4 models](model/README.md#bsim4)), bipolar transistors, diodes, resistors, capacitors and varactors |
| Schematic and layout | Device symbols and parameterized cells (PCells) |
| Physical verification | Design rule checks (DRC), layout versus schematic (LVS) and antenna checks |
| RC extraction | Rules and grids for five corners (`TYP`, `Cbest`, `Cworst`, `RCbest`, `RCworst`) |

## Getting started

On Linux, install Git, GNU Make, tar, bzip2, coreutils, findutils, diffutils, sed, awk
and either curl or wget. Allow about **7 GiB of free space** for the first
default installation. The archives and extracted files coexist during verification.

```sh
git clone https://github.com/openecos-projects/icsprout55-pdk.git
cd icsprout55-pdk
make unzip
```

The [Makefile](Makefile) in this revision downloads ten archives from the
[pinned v2 release](https://github.com/openecos-projects/icsprout55-pdk/releases/tag/v2-2026.10.28).
It checks the archives and extracted files against the [SHA-256 manifests](sha256/),
checks the three relative links in the analog library, then installs the files
and removes the archives.

### Download and disk usage

Sizes are approximate. Each optional command adds the amount shown to the
default installation.

| Command | What it installs | Download | Extracted |
| --- | --- | ---: | ---: |
| `make unzip` | Standard-cell NLDM, standard-cell and IO GDS, analog library, RC extraction rules and grids | 719 MiB | 5.46 GiB |
| `make ccs-libs` | Optional CCS timing libraries for all three standard-cell families | 5.37 GiB | 32.24 GiB |
| `make docs` | [65 optional IP manuals](docs/ip-manuals.md) | 707 MiB | 1.02 GiB |

### Download options and cleanup

- `make download` saves the default archives in the repository root. Run
  `make unzip` later to verify and install them.
- `make unzip TOOL=wget` uses wget instead of curl.
- `make unzip PROXY_USE=true` routes downloads through the third-party proxy
  configured by `PROXY_URL`. You can combine this option with `TOOL=wget`.
- Rerun `make unzip` to restore missing files. It preserves installed CCS
  libraries and local additions. If a managed file differs, the installer
  reports its path and stops. Move the file aside before retrying.
- `make clean-dir` checks for local changes and removes the installed default
  and CCS views. It leaves the PDF manuals and files tracked by Git in place.

## PDK contents

### Digital design

The v2 libraries use the `STD_0818` standard-cell release and the `IO_0901`
GPIO and pad release.

| Data | Available after cloning | Added by `make unzip` |
| --- | --- | --- |
| [Standard cells](IP/STD_cell/) | LEF, CDL, Verilog and cell lists for HVT, LVT and SVT | 48 NLDM timing files and three GDS files |
| [GPIO and pads](IP/IO/) | LEF, CDL, Verilog, cell list and 16 GPIO timing files | GPIO and pad GDS files |
| [Technology LEF](prtech/techLEF/) and [routing data](techfile/) | Layer maps, technology files and capacitance tables | RC extraction grids for five corners |

The standard-cell Verilog files come in two variants. Use `*_pg.v` for netlists
with explicit power and ground ports, or the matching `.v` file for implicit
supplies. Loading both variants defines the same modules twice.

### Analog design and device models

Cloning the repository gives you the [device models](model/), including
the protected BSIM4 cores for the 1.2 V high-threshold NMOS and PMOS.
See the [model loading examples](model/README.md#bsim4) for the library
files, process corners and terminal order.

Run `make unzip` to install the analog library. Keep the library directory
alongside `model/` and `techfile/` so its relative paths resolve. Follow the
[analog design guide](docs/analog.md) to load the library and check symbols.

### Physical verification and RC extraction

The checkout includes [DRC and antenna rules](pv/DRC/), [LVS rules](pv/LVS/),
[extraction templates](pv/CCI/), [ITF](techfile/itf/), [ICT](techfile/ict/)
and [MIPT](techfile/mipt/) files. Run `make unzip` to install the extraction
rules and grids. Select the same corner for all inputs.

Check the [IO and well-check settings](docs/analog.md#verification-settings)
before running DRC or LVS. The 1233 OS decks and the 1225 kit have different
defaults. The [RC extraction guide](docs/analog.md#rc-extraction) explains how
to adapt the examples to this kit's 1P6M stack.

## IP libraries

The standard cells and IO libraries are part of the PDK. Additional IP is
available through submodules and the [ECOS IP Library](https://factory.openecos.com/ip).

| IP | How to obtain it | What is available |
| --- | --- | --- |
| [PLL](https://github.com/openecos-projects/ics55_ecos_pll) | Git submodule | Behavioral and black-box Verilog, LEF and three `.lib` files with pin data but no timing arcs. |
| [DDR3/DDR2 PHY](https://github.com/openecos-projects/55nm-ddr3-ddr2-phy) | Git submodule | The pinned revision contains metadata and documentation only. |
| [SRAM](https://factory.openecos.com/ip/sram) and [ROM](https://factory.openecos.com/ip/rom) | Online compilers | Generate memory macros for your design. |

To populate both [submodules](.gitmodules) after cloning, run the following
command from the repository root.

```sh
git submodule update --init --recursive
```

## Documentation

- [Design rule manual](docs/ZJCX%2055nm%20Design%20Rule%20Manual_V1.1.9.pdf) and [verification settings](docs/analog.md#verification-settings)
- [Device model usage guide](model/ICsprout_v1p1_model_usage_guide.pptx) and [analog design guide](docs/analog.md)
- [LVS and extraction quick-start PDFs](docs/) and [RC extraction instructions](docs/analog.md#rc-extraction)
- [Four IP guides and release notes included in Git](docs/analog.md#ip-documentation) and [optional IP manuals](docs/ip-manuals.md)

## Verification status

| Scope | Status |
| --- | --- |
| Download and installation | The default installation was tested in a clean checkout. All 2,008 regular files and three relative links were verified. |
| EDA flows | The installation tests do not establish signoff. Check tool versions, rule options and corner selections for your design. |
| Silicon and reliability | ICS55 remains a preview. This release makes no claim of full silicon validation or production qualification. |

## Roadmap

Contributions are welcome for memory macro integration examples, power
distribution network (PDN) examples, device model tutorials and reproducible
design-flow tests.

## Version history

- **ICS55 v2 (9T)** is the default on `main`. The [VERSION](VERSION) file
  identifies this generation as `ics55-v2`. The [55LLULP1225 v1.11 release notes](docs/ICsprout55_1225_v1p11_Release_Notes.txt)
  describe the process kit revision used for the analog design files.
- **ICS55 v1 (7T)** is available on the legacy [ics55-v1 branch](https://github.com/openecos-projects/icsprout55-pdk/tree/ics55-v1).

## Contributing

Read the [contribution guide](CONTRIBUTING.md) and [code of conduct](CODE_OF_CONDUCT.md).
Sign off your commits with `git commit -s` and open a pull request. Include
the affected PDK version, the steps you ran and the results.

## License

Copyright 2025 ICsprout Integrated Circuit Co., Ltd.

This project uses the [Apache License, Version 2.0](LICENSE). Refer to the
notices in individual files and the license information in each IP submodule
for component-specific terms.

## About

[ICsprout Integrated Circuit Co., Ltd.](https://www.icsprout.com/) and the
[College of Integrated Circuits at Zhejiang University](https://ic.zju.edu.cn/)
developed ICS55. The ECOS Team at the Institute of Computing Technology,
Chinese Academy of Sciences, maintains the PDK and published the first
release in October 2025.

<p align="center">
  <a href="https://www.icsprout.com/"><img alt="ICsprout" src="https://raw.githubusercontent.com/openecos-projects/website-res/main/img/pdk/icsprout.webp" width="45%"></a>
  <a href="https://ic.zju.edu.cn/"><img alt="College of Integrated Circuits, Zhejiang University" src="https://raw.githubusercontent.com/openecos-projects/website-res/main/img/pdk/zjuic.webp" width="50%"></a>
</p>

The ECOS Team brings together the One Student One Chip and iEDA teams, with
contributors from the [Frontier System Laboratory at ICT, CAS](https://acs.ict.ac.cn/english)
and the [Beijing Institute of Open Source Chip](https://www.bosc.ac.cn/).

## Contact

For project and documentation questions, contact the ECOS Team at
[ecos-all@ict.ac.cn](mailto:ecos-all@ict.ac.cn).
