# 原始输入缺口

当前目录没有以下三个原始输入。恢复文件后放在本目录，或者用 `MOSAIC_INPUTS_DIR` 指定包含这些文件的目录。

| 现在约定的文件名 | 原脚本中的临时路径 | 已知信息 |
| --- | --- | --- |
| `original-1000x152.png` | `/tmp/codex-clipboard-TBjPXE.png` | 报告使用的原始截图，1000 × 152，SHA-256 为 `8bb55414007a1cda31d5442e9f8ec080cadee628196d3aabd9175183cc5a89cc` |
| `legacy-628x95.png` | `/tmp/codex-clipboard-TSGpby.png` | 早期使用的 628 × 95 截图；报告指出其颜色受损，无已知哈希 |
| `legacy-glyph-templates.json` | `/tmp/mosaic_assess-templates.json` | 早期明文字形样本；供灰度置信度和字体重建脚本读取，无已知哈希 |

`artifacts/mosaic-refined-replay.png` 是重放结果，哈希不符；`mosaic-analysis-full.png` 与 `mosaic-analysis-crop.png` 是展示图，尺寸也不符。现有图像不能冒充原始截图。

已保留的 `mosaic-refined-input-rgb.png` 是逆变换后的七色阶图，也不同于旧尺寸原始截图。第二轮原帖的媒体 URL 和 628 × 95 尺寸已记录在 [公开来源摘录](../../docs/sources/x-challenge-posts.json)，但尚未核对它与旧会话截图的图像内容及处理差异。
