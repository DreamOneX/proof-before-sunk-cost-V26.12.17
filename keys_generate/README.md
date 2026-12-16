# 候选串生成

本模块服务于 maki.eth 发起的第二轮公开 1 BNB 测试钱包挑战，为原帖公开截图中的 20 位遮挡区生成候选。背景及原帖规则见 [公开挑战来源](../docs/background.md)。

当前入口为 `touch_preference.py`，只需要 Python 标准库。默认读取项目的 `data/confidence.json`，支持相对路径或绝对路径指定其他输入。

从仓库根目录运行：

```sh
python3 keys_generate/touch_preference.py --limit 10
python3 keys_generate/touch_preference.py data/confidence.json --limit 100 --format json --output /tmp/bnb-candidates.json
python3 keys_generate/touch_preference.py --min-confidence 10 --min-joint-confidence 0 --limit 100 --no-score
```

主要参数：

| 参数 | 含义 |
| --- | --- |
| `--min-confidence` | 单字符支持度门槛，百分比，默认 10 |
| `--min-joint-confidence` | 联合支持度门槛，百分比，默认 0，仍排除零项 |
| `--limit` | 输出数量，默认 100，`all` 表示全部 |
| `--order desc/asc` | 按综合评分降序或升序，默认降序 |
| `--no-score` | 只输出候选字符串 |
| `--format text/json` | 文本或 JSON 输出 |
| `--output` | 输出文件，不指定则输出到终端 |

综合评分是输入因子的乘积；联合表与单字符因子有位置重叠，不能把评分当作完整串真实正确率。`--limit all` 的数量随阈值变化，当前保存的历史结果位于 `data/candidates.tsv`。

最终实验使用 `--min-confidence 0.1 --min-joint-confidence 0.1 --order desc --limit all`，即两项支持度阈值均为 `0.1%`，共生成 82,944 条候选。实验操作者通过 `eky` 对该批候选逐一进行地址匹配，全部未命中。原命令、输入来源与结果解释见[最终候选生成与匹配结果](../data/README.md#最终候选生成与匹配结果)。

## 留存范围

早期的 `touch.py` 与 `touch_multi.py` 已移出本仓库。两者使用的输入结构与当前 `data/confidence.json` 不兼容，本目录仅保留 `touch_preference.py`。

旧数据副本仍保存在 [`data/archive/`](../data/archive/)。[文件清单](../docs/file-manifest.json)保留旧脚本的迁移路径与哈希，并标记其已移出仓库。
