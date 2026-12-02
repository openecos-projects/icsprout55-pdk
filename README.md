<div align="justify">

# ICsprout55 Open Source PDK

## Todo

- RAMs, SPICE models, PDN, RC extraction, etc.
- More user guides, tutorials, and datasheets.

## Usage

Install `bzip2`, then clone the repository with its PLL and DDR PHY submodules and download the pinned v2 assets.

```bash
git clone --recursive https://github.com/openecos-projects/icsprout55-pdk
cd icsprout55-pdk
make unzip
```

Add these options to `make unzip` as needed.

- `TOOL=wget` uses `wget` in place of the default `curl`.
- `PROXY_USE=true` routes GitHub downloads through the configured proxy.
- `KEEP_ARCHIVES=true` retains the downloaded `.tar.bz2` files for reuse.

Run `make docs` to download optional standard-cell and IO PDF manuals.

The default `main` branch contains ICS55 v2 (9T). For ICS55 v1 (7T),
clone the `ics55-v1` branch or check out a v1 release tag. The root `VERSION` file contains `ics55-v2`. Software can read this line to identify the PDK data version.

## IP libraries

IP for ICS55 includes [IO libraries](IP/IO/), [standard cell libraries](IP/STD_cell/), [PLL](https://github.com/openecos-projects/ics55_ecos_pll), [DDR3/DDR2 PHY](https://github.com/openecos-projects/55nm-ddr3-ddr2-phy), SRAM, and ROM. Use the **[SRAM Compiler](https://factory.openecos.com/ip/sram)** and **[ROM Compiler](https://factory.openecos.com/ip/rom)** to generate memory macros for your design. See the [ECOS IP Library](https://factory.openecos.com/ip) for documentation and project status.

## Introduction

The **ICsprout 55nm Open Source PDK** (hereinafter referred to as ICS55) is an open source [Process Design Kit](https://en.wikipedia.org/wiki/Process_design_kit) independently developed by ICsprout Integrated Circuit Co., Ltd. (hereinafter referred to as ICsprout) and College of Integrated Circuits Zhejiang University (hereinafter referred to as IC, ZJU), maintained and released (first released in October 2025) by **ECOS Team, Institute of Computing Technology, Chinese Academy of Sciences (hereinafter referred to as ECOS Team).** A significant breakthrough in the global open source chip ecosystem, **ICS55 represents the industry's most advanced open source process node at the time of its release**. Built on mature 55nm CMOS process technology, it provides a complete and production-proven design rule files, device models, standard cell libraries, and parameterized cells. It fully supports the backend physical design flow of digital integrated circuits, including key steps such as logic synthesis, place and route, and physical verification, etc. Ultimately, it can be taped out on ICsprout's own production lines.

The open-source release of ICS55 revolutionizes the traditional challenges of **high barriers and high costs** in chip design. By providing universities, research institutions, and the open-source community with a complete path from chip design to tapeout, it empowers researchers and developers to transform their wildest ideas into physical silicon. Furthermore, thanks to the advanced nature of the 55nm process node within the open-source chip field, the complexity and flexibility of future open-source chip designs will be significantly enhanced, providing a powerful boost to the development of an open-source chip ecosystem and the cultivation of chip talent.

<p align="center">
    <a href="http://www.icsprout.com" target="_blank">
        <img alt="" src="https://raw.githubusercontent.com/openecos-projects/website-res/main/img/pdk/icsprout.webp" width="45%" align="middle">
    </a>&nbsp;&nbsp;&nbsp;&nbsp;
    <a href="https://ic.zju.edu.cn" target="_blank">
        <img alt="" src="https://raw.githubusercontent.com/openecos-projects/website-res/main/img/pdk/zjuic.webp" width="50%" align="middle">
    </a>
</p>

## Status

</div>

> [!WARNING]
> ICsprout currently offers the PDK contents as a preview release only!

<div align="justify">

ICS55 is currently still in the development verification and iterative optimization phase and has not yet passed full silicon testing and reliability certification. **Therefore, it is strictly prohibited for use in any form of commercial mass production tapeout projects!** According to internal decisions by ICsprout and ECOS Team, the first engineering batch tapeout shuttle of ICS55 is tentatively scheduled for December 2025. The data obtained from this tapeout will provide critical data for evaluating the PDK's process performance and reliability. Furthermore, it is important to note that **​​even after multiple successful tapeouts in the future, there is still no guarantee that the PDK has reached commercial mass production.** For the foreseeable future, ICS55 will only support small-batch test tapeouts for talent development and academic research. Currently, the ECOS Team is closely collaborating with ICsprout to continuously fix and optimize potential issues in ICS55, and is committed to improving its compatibility and stability with mainstream open source EDA tool chains. We sincerely thanks global open source communities for their continued attention and support, and will promptly share the latest progress of ICS55 with communities after the first round of tapeout.

## Contents

The ICsprout55 v2 (9T) layout is shown below. `make docs` installs optional PDF manuals in the IO and standard-cell `doc/` directories.

```
├── VERSION                                  # ics55-v2
├── Makefile
├── release-assets.sha256
├── release-files.sha256
├── release-docs.sha256
├── release-doc-files.sha256
├── docs/
│   ├── ip-manuals.md
│   ├── liberty-timing-sense-audit-2026-10-14.md
│   ├── quick-start_on_ICsprout_calibrelvs.pdf # Calibre LVS quick start
│   └── ZJCX 55nm Design Rule Manual_V1.1.9.pdf
├── IP/
│   ├── DDR_PHY/
│   │   └── 55nm-ddr3-ddr2-phy/               # DDR3/DDR2 PHY submodule
│   ├── PLL/
│   │   └── ics55_ecos_pll/                   # PLL submodule
│   ├── IO/
│   │   ├── cdl/
│   │   ├── cell_list/
│   │   ├── doc/
│   │   ├── gds/                             # Populated by make unzip
│   │   ├── lef/
│   │   ├── liberty/
│   │   └── verilog/
│   └── STD_cell/
│       ├── ICsprout55_SC9T_BASIC_HVT/
│       │   ├── cdl/
│       │   ├── cell_list/
│       │   ├── doc/
│       │   ├── gds/                         # Populated by make unzip
│       │   ├── lef/
│       │   ├── liberty/                     # Populated by make unzip
│       │   └── verilog/
│       ├── ICsprout55_SC9T_BASIC_LVT/
│       │   ├── cdl/
│       │   ├── cell_list/
│       │   ├── doc/
│       │   ├── gds/                         # Populated by make unzip
│       │   ├── lef/
│       │   ├── liberty/                     # Populated by make unzip
│       │   └── verilog/
│       └── ICsprout55_SC9T_BASIC_SVT/
│           ├── cdl/
│           ├── cell_list/
│           ├── doc/
│           ├── gds/                         # Populated by make unzip
│           ├── lef/
│           ├── liberty/                     # Populated by make unzip
│           └── verilog/
├── prtech/
│   └── techLEF/
│       ├── N551P6M.lef
│       └── N551P6M_ecos.lef
├── techfile/
│   ├── icsprout55.layermap
│   ├── ICsprout55_Cbest.captab
│   ├── ICsprout55_Cbest.tech
│   ├── ICsprout55_Cworst.captab
│   ├── ICsprout55_Cworst.tech
│   ├── ICsprout55_RCbest.captab
│   ├── ICsprout55_RCbest.tech
│   ├── ICsprout55_RCworst.captab
│   ├── ICsprout55_RCworst.tech
│   ├── ICsprout55_TYP.captab
│   └── ICsprout55_TYP.tech
└── pv/
    ├── DRC/
    │   ├── ICsprout_CalDRC_55LLULP1233_REV1_0_OS.ant
    │   └── ICsprout_CalDRC_55LLULP1233_REV1_0_OS.drc
    └── LVS/
        ├── ICsprout_CalLVS_55LLULP1233_REV1_0_OS.lvs
        └── subckt.sp
```

## About

### ICsprout

ICsprout is a semiconductor foundry co-founded in 2021 by the Zhejiang Provincial Government and Zhejiang University. Leveraging an advanced 12-inch wafer pilot line, the company has built a process portfolio covering multiple nodes and categories. **​It not only offers mature 180nm and 55nm CMOS processes but also possesses specialized process capabilities such as 55nm embedded Flash (eFlash) and 180nm BCD (Bipolar-CMOS-DMOS)​**, these can extensively meet diverse manufacturing needs for analog, mixed-signal, power devices, IoT chips, etc. As a rising star and key player in China's domestic semiconductor ecosystem, ICsprout is actively promoting in-depth communication and collaboration among universities, research institutions, and open source communities in the fields of open source PDK and chip foundry services. Guided by the principles of ​​**open-source sharing**​​ and **​​independent innovation​**​, the company is committed to building a comprehensive technology platform centered on talent development and scientific research , contributing significantly to addressing the shortage of semiconductor talent and leading the development of the open source chip ecosystem.

### ECOS Team

ECOS Team's name, derived from the initials of EDA, Chip, OneStudentOneChip, and System, also represents the first four letters of Ecosystem, signifying "ecosystem". The ECOS Team was formed by the merger of the original "One Student One Chip" Team and the original "iEDA" Team. Its members primarily come from the [Frontier System Laboratory, Center for Advanced Computer Systems, Institute of Computing Technology, Chinese Academy of Sciences](https://acs.ict.ac.cn/english) and [Beijing Institute of Open Source Chip](https://www.bosc.ac.cn), etc. ECOS Team is committed to building open-source chip design solutions and its supporting technology ecosystem, using the concept of **"open source"** to innovate chip design methods, and realizing the ultimate vision of **"lowering the threshold of chip design with open source and empowering thousands of industries".**

## Contribution

The ICsprout and ECOS Team sincerely invite open source teams, experts, scholars, and enthusiasts from fields such as open source PDKs, open source EDA tools, digital IP and SoC design, backend design flows, and chip design cloud platforms to participate in the subsequent iterations and optimizations of ICS55. **We firmly believe that the successful experience of cross-domain, multi-party collaboration worldwide is applicable not only to open-source software but also to hardcore projects like open-source PDKs.​** ​Therefore, if you are passionate about this or have any questions or valuable ideas, please do not hesitate to contact us at any time. Thank you! Finally, **the ​ICsprout and ECOS Team express their highest respect to the pioneers of open-source PDKs (such as SkyWater/Google, GlobalFoundries/Google, IHP, etc.) for their outstanding contributions to the development of open-source chips!** We will do our best to apply the valuable experiences we have learned from them to the maintenance of ICS55, so that more people can freely and cost-effectively complete chip design using the 55nm process.

ICS55 is licensed under the Apache 2.0 Open Source License, which primarily **allows users to modify the code and use it as either closed-source or open-source products (i.e., commercially friendly). However, it requires that copyright, patent, trademark, and attribution notices in the original code be retained when distributing the software, and that the modifications be noted in the header comments of the modified files.** The release, use, and distribution of ICS55 are governed by the terms of the [Apache 2.0 Open Source License](https://github.com/openecos-projects/icsprout55-pdk/blob/main/LICENSE). To strictly comply with the license requirements and ensure legal enforceability extends to every component file, each source file in ICS55 contains an Apache 2.0 license header information. **This measure is intended to provide clear licensing guidance to all users, ensuring that they can freely use, modify, and distribute the relevant design files in compliance with the terms of the license.**

```
Copyright 2025 ICsprout Integrated Circuit Co., Ltd.

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
```

## Contact Us

| Name | Company | E-mail | Roles |
| - | - | - | - |
| ECOS Team | Institute of Computing Technology, Chinese Academy of Sciences | [ecos-all@ict.ac.cn](mailto:ecos-all@ict.ac.cn) | Project management, Document maintenance |

</div>
