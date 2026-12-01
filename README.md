# GeoAPL 实验复现

本仓库用于复现逐任务空间合约（B）与可复用空间模式（C）的先导对照。测试范围内尚未观察到 C 的独立优势。保存了可执行的评分器、模型提交、冻结题目和评分结果。

## 运行

使用 Python 3.11。在仓库根目录运行：

~~~sh
python -m pip install -r requirements.txt
python verify.py
~~~

脚本运行单元测试并重放全部四个批次。重放使用归档的模型提交，无需 API 密钥。再次采样模型需要相应的 Codex 模型环境，重放不保证新采样结果相同。防洪批次验证同环境下两次重放产物的哈希，并比较归档评分。跨操作系统的产物字节可能随换行约定而变化。

## 实验材料

| 批次 | 入口 | B 与 C | 模型 |
| --- | --- | --- | --- |
| 防洪选址先导 | [评分](runs/subagent-01/scores.json) | 各 2/2 | GPT‑6.2 Sol |
| GeoAgentEval 学校接驳改编题 | [评分](runs/geoagenteval-01/scores.json) | 各 4/4 | GPT‑6.2 Sol |
| 距离与量词语义 | [题面、提交和评分](runs/heldout-01) | 各 20/20 | GPT‑6.2 Sol、GPT‑6.2 Astra |
| 分支工作流修订 | [题面、提交和评分](runs/workflow-01) | 各 4/4 | GPT‑6.2 Sol、GPT‑5.6 Sol |

推理档位均为 medium。分母统计题目与模型的配对。后两批没有需要组合检查器纠正的实际模型错误。相同检查器可应用于归一化后的逐任务合约。人工注入的冲突漏报用于校准检查器。

本结果限于冻结题目与模型。前两批包括合成地块与 GeoAgentEval 的合成 GIS 场景。后两批通过固定距离证据核对空间语义与工作流变更。更长、信息更隐含的真实 GIS 工作流尚待评测。

GeoAgentEval 场景来自 [hsd2514/geoagenteval 固定提交](https://github.com/hsd2514/geoagenteval/tree/3da32ce6eb13dac8e0ac263e1e9830da67b8a56b)。场景 SQL 和上游许可证保存在 [学校接驳实验目录](runs/geoagenteval-01)。本仓库执行的是改编题。

## English

Run the two commands above to reproduce the four archived evaluations without an API key. The comparison observed no independent advantage of reusable patterns over per-task spatial contracts on the tested tasks. The shared composition checker detected injected contradictions in both representations. Model outputs, scores and evaluation code are included.
