# 社区贡献 / Community contributions

**本目录中的内容暂不保证正确性。** 这些规则可用于设计自查，不能替代正式签核。

**Correctness is not guaranteed at this time.** Use these community checks for design review. They cannot replace formal signoff.

## 规则选择 / Choosing a rule deck

| 用途 / Task | 入口 / Entry point | 说明 / Guidance |
| --- | --- | --- |
| 模块快速预览 / Quick block preview | [pr-50 DRC](pr-50/pv/klayout/drc/ics55.drc) | 适合日常迭代，仅供预览。 / Use during block development for quick feedback only. |
| 流片前复核 / Pre-tapeout review | [pr-58 DRC](pr-58/pv/klayout/drc/ics55.drc) | 建议用这套规则复核完整芯片。 / Use this deck to recheck the full chip before tapeout. |
| 版图与原理图对比 / LVS | [pr-58 LVS](pr-58/pv/klayout/lvs/ics55.lvs) | 两套流程共用此入口。 / Both flows share this deck. |

检查整芯片时，建议显式设置 `-rd chip_level=on`。`pr-58` 的上述 DRC 入口默认使用 `auto`，未检测到密封环标记时会跳过芯片边界和密封环检查。`pr-50` 默认使用 `on`，检查没有芯片边界的模块时可能报告 `CHIPEDGE_EN_1`。

For a full chip, explicitly set `-rd chip_level=on`. The linked `pr-58` DRC entry point defaults to `auto`, which skips chip-edge and seal-ring checks when it finds no seal-ring marker. The `pr-50` deck defaults to `on` and may report `CHIPEDGE_EN_1` on blocks without a chip boundary.

## 目录与来源 / Directories and sources

| 目录 / Directory | 贡献 / Contributions | 内容 / Contents |
| --- | --- | --- |
| [pr-50](pr-50/) | [#50](https://github.com/openecos-projects/icsprout55-pdk/pull/50), [#60](https://github.com/openecos-projects/icsprout55-pdk/pull/60) | DRC, density and antenna checks, generators, filler, seal ring and tests |
| [pr-58](pr-58/) | [#58](https://github.com/openecos-projects/icsprout55-pdk/pull/58), [#65](https://github.com/openecos-projects/icsprout55-pdk/pull/65) | DRC, shared LVS, models, libraries, demos and OpenPDK build files |

子目录沿用原仓库的相对路径。部分脚本和构建步骤依赖主仓库中的其他文件，运行前请核对路径和依赖。两套规则的已知差异见[社区测试报告](https://github.com/openecos-projects/icsprout55-pdk/pull/60#issuecomment-8132292696)。

The subdirectories preserve paths relative to the original repository root. Some scripts and build steps depend on files elsewhere in the main repository. Check paths and dependencies before running them. See the [community test report](https://github.com/openecos-projects/icsprout55-pdk/pull/60#issuecomment-8132292696) for known differences.
