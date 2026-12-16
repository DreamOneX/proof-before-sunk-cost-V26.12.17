# 数据入口

这些数据来自 maki.eth 第二轮公开 1 BNB 测试钱包挑战的截图分析。工作背景、原帖邀请与两轮区别见 [公开挑战来源](../docs/background.md)。

| 文件 | 用途与来源 |
| --- | --- |
| `confidence.json` | 由 `mosaic` 推断结果汇总、重组而成的候选生成器输入，原位于根目录。含 20 个位置的单字符支持度、第 1/8 位和第 1/2 位的联合支持度，以及单位、模型假设、未校准标记和来源 SHA-256。 |
| `candidates.tsv` | 原根目录 `keys.txt`。82,944 行，每行两列：20 位十六进制候选串、综合评分。 |
| `archive/confidence-keygen-original.json` | 原 `keys_generate/confidence.json`。数值和正式版本一致，但缺少顶层模型元数据。 |
| `archive/candidates-keygen-original.tsv` | 原 `keys_generate/keys.txt`，与正式候选文件逐字节相同。 |

## 从推断结果重建

`confidence.json` 的来源是 [`mosaic-refined-inference-json-full.json`](../mosaic/artifacts/mosaic-refined-inference-json-full.json)，不是独立的人工输入。该来源包含 `σ=2.5` 下的 8 个情景：`lcd` / `lcd-adjusted` 两种字形模型、`floor` / `round` 两种取整规则、`0` / `0.25` 像素两种水平相位的全部组合。

对每个数组元素取 8 情景的等权平均，再乘以 100 转为百分比；数组的字符顺序为 `0123456789abcdef`。字段映射为：

| 推断记录字段 | `confidence.json` 字段 | 索引转换 |
| --- | --- | --- |
| `marginals[i][j]` | `single_character[str(i + 1)][alphabet[j]]` | 遮挡区位置由从 0 开始改为从 1 开始 |
| `joint_1_8[i][j]` | `joint_character.positions_1_8.support_percent[alphabet[i]][alphabet[j]]` | 行对应第 1 位，列对应第 8 位 |
| `joint_1_2[i][j]` | `joint_character.positions_1_2.support_percent[alphabet[i]][alphabet[j]]` | 行对应第 1 位，列对应第 2 位 |

顶层元数据记录汇总规则、单位与模型局限；`source_records_sha256` 与来源文件的 SHA-256 一致。按上述规则重建的全部 832 个支持度数值（`20 × 16 + 2 × 16 × 16`）与现有文件逐项完全相等。原独立导出脚本未留存，但现有推断记录足以重建这些数值。

完整 24 情景敏感性结果另存于 [`mosaic-refined-inference-main.json`](../mosaic/artifacts/mosaic-refined-inference-main.json)；`confidence.json` 使用的是上述 `σ=2.5` 的 8 情景汇总。

## 数据结构与评分含义

`confidence.json` 的主要结构：

```text
single_character["位置"]["字符"] -> 支持度百分比
joint_character[规则名].positions -> 两个位置，均从 1 开始
joint_character[规则名].support_percent["字符1"]["字符2"] -> 联合支持度百分比
```

每个单字符分布合计约 100%，每个联合矩阵合计约 100%。这些数值的含义与局限见 [条件支持度报告](../docs/mosaic-confidence.md)。

`touch_preference.py` 将单字符及联合表作为概率因子相乘，所得评分用于排序；多个因子可能覆盖同一位置，评分不等于经过校准的完整串联合概率。

## 最终候选生成与匹配结果

最终阶段由实验操作者手动执行。输入为按上述报告条件汇总、重组的 `confidence.json`，候选生成命令为：

```sh
python touch_preference.py confidence.json --min-confidence 0.1 --min-joint-confidence 0.1 --order desc --limit all --output keys.txt
```

这是目录整理前的命令；当前脚本、输入和输出分别对应 `keys_generate/touch_preference.py`、`data/confidence.json` 与 `data/candidates.tsv`。两项阈值的单位均为百分比，因此 `0.1` 表示 `0.1%`；`--limit all` 输出通过全部单字符与联合表约束的候选，降序参数只影响尝试顺序。

按当前输入与这两项阈值核算，候选总数为 **82,944**。归档文件恰有 82,944 条唯一候选，且全部满足这些约束，因此覆盖了这组条件下的完整候选集合。

实验操作者随后使用 `eky` 对这批候选逐一完成私钥对应的地址派生，并与第二轮实验钱包的目标地址比较，**没有得到匹配结果**。这是一项候选集合验证的阴性结果。在可见前缀、目标地址和匹配实现正确，且全部候选均已完整处理的前提下，它排除了这批候选；不能据此排除其余后缀，或单独判定失败来自字形近似、采样模型、阈值筛选还是题面与地址的对应关系。

候选匹配的执行与未命中结果由实验操作者补充记录。本次目录整理核对了输入来源、阈值与归档候选集合的对应关系，没有重新执行密钥匹配。`eky` 为两轮共用工具，通过源码注释与常量切换候选来源和目标配置；归档快照启用第一轮枚举，第二轮候选文件读取方式保留在注释中，详见[模块说明](../eky/README.md)。
