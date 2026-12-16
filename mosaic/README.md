# 马赛克分析工作区

本模块分析 maki.eth 发起的第二轮公开 1 BNB 测试钱包挑战，研究原帖中末尾 20 位马赛克的信息泄漏。公开邀请、规则和两轮实验的区别见 [工作背景](../docs/background.md)。

本模块的 8 情景推断结果汇总、重组为 `confidence.json`。最终阶段由实验操作者按单字符与联合支持度均不低于 `0.1%` 的条件生成全部 82,944 条候选，并通过 `eky` 逐一匹配第二轮目标地址，结果全部未命中。原生成命令与结果范围见[候选验证记录](../data/README.md#最终候选生成与匹配结果)。

`scripts/` 保存分析代码，`artifacts/` 保存整理前已经存在的实验结果。新结果默认写入 `runs/`，读取中间结果时优先使用 `runs/` 中的同名文件，再回退到 `artifacts/`。

Python 脚本通过 `scripts/mosaic_paths.py` 定位路径，不再依赖旧会话的 `/tmp` 文件。可用 `MOSAIC_INPUTS_DIR` 指定原始输入目录，用 `MOSAIC_OUTPUT_DIR` 指定新结果目录；默认分别是 `mosaic/inputs/` 和 `mosaic/runs/`。如需完全使用历史中间结果，选择一个空的新输出目录。

## 依赖

Python 3.10 及以上，依赖为 NumPy、SciPy、Pillow。`requirements.txt` 仅列出依赖名称，原实验环境没有版本锁定记录。

在项目内创建独立环境的一种方式：

```sh
uv venv mosaic/.venv
uv pip install --python mosaic/.venv/bin/python -r mosaic/requirements.txt
```

下列示例中的 `python3` 应指向具备这些依赖的解释器。

## 已保存的主要结果

| 文件，均位于 `artifacts/` | 内容 |
| --- | --- |
| `mosaic-refined-inference-main.json` | 24 情景单字符边缘支持度和两组双字符联合支持度 |
| `mosaic-refined-inference-json-full.json` | `σ=2.5` 的 8 情景，等权汇总并重组字段后得到候选生成器读取的 `data/confidence.json` |
| `mosaic-refined-glyph-padded.json` | 修正相邻字符越界影响后的明文字形 |
| `mosaic-lcd-binary-templates.json` | 近似 LCD 字体模板，补充缺失的 `e`、`7` |
| `mosaic-reconstruct-font-templates.json` | 旧字体模板，主推断脚本仍会加载，供 `old-raw` / `old-scaled` 对照模型使用 |
| `mosaic-refined-target-rgb.npy` | 实测色块 RGB，形状为 3 × 20 × 3 |
| `mosaic-refined-input-*.npy` | 逆变换的浮点图像、七色阶图像 |
| `mosaic-refined-assess-*-results.json` | 留出、相位、尾部等评估结果 |
| `mosaic-refined-replay.png` | 模型重放图，虽为 1000 × 152，但不是报告原图 |
| `mosaic-analysis-full.png`、`mosaic-analysis-crop.png` | 分析展示图，不是报告哈希对应的输入 |

历史 JSON 中的 `/tmp` 或 Windows 字体路径保留为来源记录。

## 实验归档判断

按最终分析链的依赖关系，以下 4 个脚本和对应的 7 个结果适合归入历史实验。表中脚本目前位于 `scripts/`，结果位于 `artifacts/`。

| 旧脚本 | 对应旧结果 | 归档依据 |
| --- | --- | --- |
| `mosaic-font-fit.py` | `mosaic-font-results.json`、`mosaic-font-comparison.png` | 早期灰度字体搜索，已由后续字形重建与 RGB 拟合替代；还依赖缺失的旧截图。 |
| `mosaic-reconstruct-fonts.py` | `mosaic-reconstruct-font-ranking.json`、`mosaic-reconstruct-font-comparison.png` | 早期灰度字形重建，依赖缺失的 `legacy-glyph-templates.json`；其模板产物另有保留要求，见下文。 |
| `mosaic-confidence.py` | `mosaic-confidence-results.json` | 早期灰度支持度计算，最终报告采用 `mosaic-refined-inference.py` 的 RGB 分析；旧输入也未完整保留。 |
| `mosaic-lcd-fit.py` | `mosaic-lcd-ranking.json`、`mosaic-lcd-templates.json` | 早期 LCD 拟合，最终 LCD 分析使用 `mosaic-lcd-binary-fit.py` 生成的模板。 |

另有 `mosaic-refined-inference-first.json`：仅含早期 2 情景结果，已被完整 24 情景结果覆盖，适合与上述旧结果一并归档。合计为 4 个脚本、8 个结果文件。

**`mosaic-reconstruct-font-templates.json` 仍是主推断脚本的依赖。** 即使只选择 LCD 模型，脚本也会在启动时加载该文件，因此不能随旧重建脚本一起移走。`mosaic-lcd-render.c` 及历史渲染器二进制也仍被 `mosaic-lcd-binary-fit.py` 使用，属于保留链路。

`mosaic-refined-assess-phase.py`、`mosaic-refined-assess-tail.py` 及其结果属于相位和尾部敏感性的辅助证据，保留在评估材料中。逆变换、边界清理、二值 LCD 拟合、主推断、留出检验和 RGB 差异评估，以及这些步骤的输入与结果，构成最终分析的主要留存材料。

以上记录归档判断，文件仍保留在现有位置。旧脚本依赖同目录的 `mosaic_paths`；移动脚本时还需处理该导入路径。

## 可使用现有中间结果的脚本

从仓库根目录运行，例如：

```sh
python3 mosaic/scripts/mosaic-refined-boundaries.py
python3 mosaic/scripts/mosaic-refined-assess-rgb.py
python3 mosaic/scripts/mosaic-refined-assess-holdout.py
python3 mosaic/scripts/mosaic-refined-assess-phase.py
python3 mosaic/scripts/mosaic-refined-assess-tail.py
```

使用与主报告对应的 24 情景参数重新推断：

```sh
python3 mosaic/scripts/mosaic-refined-inference.py --models lcd lcd-adjusted --rounding floor round --sigmas 1.5 2.5 3.5 --phases 0 0.25 --joint
```

仅生成正式数据来源使用的 8 情景，将 `--sigmas` 改为 `2.5`。图构建和联合分布计算可能耗时，整理目录时未重新执行完整推断。

## 从原始输入开始复现

目前缺少三个原始输入，文件名、尺寸和已知哈希见 [inputs/README.md](inputs/README.md)。现有材料支持中间步骤的重跑，尚不支持从原图开始完整复现。

主要阶段：

1. `mosaic-refined-inverse.py`：用原始 1000 × 152 截图恢复 628 × 95 图像并提取明文字形；还读取旧尺寸截图作误差比较。
2. `mosaic-refined-boundaries.py`：清理相邻字形边界，生成带 padding 的字形。
3. `mosaic-lcd-binary-fit.py`：调用 C 渲染器拟合缺失字形。需要 FreeType 开发环境和 `/mnt/c/Windows/Fonts/msyh.ttc`。该字体路径仍固定在 C 源码中。
4. `mosaic-refined-inference.py`：通过已有目标 RGB 和字形模板计算单字符及联合支持度。
5. `mosaic-refined-assess-*.py`：检查字形误差、相位和尾部敏感性。

渲染器源码位于 `scripts/mosaic-lcd-render.c`，历史二进制在 `artifacts/mosaic-lcd-render`。在具备 FreeType 和指定字体的环境下，可以在 `runs/` 重新编译，让后续脚本优先使用新程序：

```sh
mkdir -p mosaic/runs
cc mosaic/scripts/mosaic-lcd-render.c -o mosaic/runs/mosaic-lcd-render $(pkg-config --cflags --libs freetype2)
```

候选生成器读取的 `data/confidence.json` 可由保留的 8 情景推断结果重建，字段映射与核验结果见[数据说明](../data/README.md#从推断结果重建)。独立导出脚本未留存，但来源与汇总规则明确。

现存代码没有独立生成 `mosaic-refined-target-rgb.npy` 的采样脚本，该步骤仍依赖保留的数组。项目已结束，该缺口记录在[归档状态](../docs/work-status.md)。
