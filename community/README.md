# 社区贡献 / Community contributions

**本目录中的内容暂不保证正确性。** 这些规则可用于设计自查，不能替代正式签核。

**Correctness is not guaranteed at this time.** Use these community checks for design review. They cannot replace formal signoff.

## 临时目录安排 / Temporary layout

感谢 [@trabdelbasset](https://github.com/trabdelbasset) 和 [@ckdur](https://github.com/ckdur) 的贡献。
这次整理只为让两份贡献共用一个目录并避免同名文件互相覆盖。当前路径、文件名和默认入口都是临时安排。两位贡献者可随时调整目录、重命名文件、合并重复功能或更换默认入口。

Thanks to [@trabdelbasset](https://github.com/trabdelbasset) and [@ckdur](https://github.com/ckdur) for both contributions.
The current paths, filenames and default entry points are temporary. They let both contributions share one tree without overwriting each other. Both contributors are welcome to reorganize files, combine overlapping functionality or change the defaults at any time.

## 规则选择 / Choosing a rule deck

| 用途 / Task | 入口 / Entry point | 来源 / Source |
| --- | --- | --- |
| 模块快速预览 / Quick block preview only | [Preview DRC](pv/klayout/preview/ics55.drc) | [#50](https://github.com/openecos-projects/icsprout55-pdk/pull/50), [#60](https://github.com/openecos-projects/icsprout55-pdk/pull/60) |
| 流片前整芯片复核 / Full-chip review before tapeout | [DRC](pv/klayout/drc/ics55.drc) | [#58](https://github.com/openecos-projects/icsprout55-pdk/pull/58), [#65](https://github.com/openecos-projects/icsprout55-pdk/pull/65) |
| 两套流程共用 / Shared LVS | [LVS](pv/klayout/lvs/ics55.lvs) | [#58](https://github.com/openecos-projects/icsprout55-pdk/pull/58), [#65](https://github.com/openecos-projects/icsprout55-pdk/pull/65) |

整芯片复核时建议显式设置 `-rd chip_level=on`。默认 DRC 入口使用 `auto`，未检测到密封环标记时会跳过芯片边界和密封环检查。快速预览默认使用 `on`，检查模块时可能报告 `CHIPEDGE_EN_1`。

For a full chip, explicitly set `-rd chip_level=on`. The default DRC entry point uses `auto`, which skips chip-edge and seal-ring checks when it finds no seal-ring marker. The preview deck defaults to `on` and may report `CHIPEDGE_EN_1` on blocks.

[入口与参数 / Entry points and options](pv/klayout/README.md) · [社区测试报告 / Community test report](https://github.com/openecos-projects/icsprout55-pdk/pull/60#issuecomment-8132292696)

## 目录 / Directory guide

| 目录 / Directory | 内容 / Contents |
| --- | --- |
| [IP](IP/) | 社区单元库及填充单元 / Community cell libraries and density fillers |
| [model](model/) | 仿真模型 / Simulation models |
| [tech](tech/) | 工艺配置、规则和转换脚本 / Technology files, rules and conversion scripts |
| [pv](pv/) | 物理验证入口、预览规则及生成器 / Verification entry points, preview decks and generator |
| [demo](demo/) | 示例设计 / Example designs |
| [tests](tests/) | 预览规则和独立脚本的回归测试 / Regression tests for preview decks and standalone scripts |

## 使用 / Getting started

在仓库根目录运行以下命令。已解压对应版本的发布包时可跳过第一步。构建产物位于 `community/ics55/`。

Run these commands at the repository root. Skip the first command if the matching release is already unpacked. The build writes to `community/ics55/`.

```sh
make unzip
make -C community openpdk
```

[安装与示例 / Installation and demos](OPENPDK.md)

检查预览规则是否与生成器一致，并运行测试。测试使用 Python 3、pytest、Python 的 `klayout` 包、KLayout 命令行程序和 `tclsh`。

Check that the preview decks match the generator and run the tests. The suite uses Python 3, pytest, the Python `klayout` package, the KLayout CLI and `tclsh`.

```sh
python3 community/pv/klayout/tools/svrf2klayout.py --check
python3 -m pytest -q community/tests
```

本次验证使用 KLayout CLI 0.30.7。0.29.7 缺少部分规则依赖的 `Polygon#properties` 接口。

The regression suite passed with KLayout CLI 0.30.7. Some checks use `Polygon#properties`, which is unavailable in 0.29.7.
