# Protein Folding Skills

[![Agent Skills](https://img.shields.io/badge/Agent_Skills-3_modules-226852)](#三个模块)
[![快速开始](https://img.shields.io/badge/快速开始-安装-655B99)](#快速开始)
[![评测](https://img.shields.io/badge/CASP16-Qwen_and_Kimi-22647B)](#评测结果)
[![English](https://img.shields.io/badge/README-English-555555)](README.md)

**面向蛋白质折叠闭卷评测的三个编程智能体技能。**

[结构对照](evaluation/structures.md) · [快速开始](#快速开始) · [Kimi 结果](#kimi-k32-flash) · [复算 Qwen 结果](#qwen4-35b-a3b) · [换底座做对照](evaluation/README.zh-CN.md#换底座)

**研究预览版，持续更新中。** 41 道开发题中，34 道有配对成绩，另有 7 道待核。在这 34 道题上，Qwen4-35B-A3B 有、无 Skill 的 **GDT_TS 均分分别为 10.806 和 7.219**。其中 21 道题既提高了分数，又减少了输出 token。

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/structures/domain-context.png">
  <img src="assets/structures/domain-context.gif" alt="T1239v1 无 Skill、有 Skill 与 CASP16 实验结构。彩色区域为第 4 个结构域。整题 GDT_TS 从 12.46 升至 23.27，该结构域从 19.70 升至 44.70。">
</picture>

**图 1. T1239v1 的局部与整体对照。** **a**，两份最终预测与实验参考。彩色部分是第 4 个结构域，灰色是其余部分。各结构域的相对位置仍有明显差异。**b**，放大第 402–467 号残基。有 Skill 的预测和参考结构中都能看到两段长螺旋在同一端相连。动图仅旋转视角，结构保持不变。这是双方首试均有效的 18 题中，整题提分最大的一例。

[高清静态图](assets/structures/domain-context.png) · [四个结构域逐一对照](evaluation/structures.md#one-target-four-domains) · [查看全部 18 组](evaluation/structures.md#paired-predictions)

## 工作流程

同一个智能体需要跨多次工具调用完成一道题。工作流模块记录进度，另外两个模块分别帮助它比较候选结构、检查提交文件。即使新候选未通过检查，智能体也能保留上一份有效提交。

[![三个模块共享工作目录。检查失败时，智能体保留原有提交并记录失败原因。](assets/architecture.zh-CN.png)](assets/architecture.zh-CN.png)

## 快速开始

使用 Python 3.11+ 即可离线运行示例、复算表格。新实验需另备[推理执行端](evaluation/HOST.zh-CN.md)。客户端验收和跨底座对照仍在推进。

**1. 回放一次失败。** 克隆仓库后运行[合成 CSV 示例](examples/receipt-replay/README.md#中文说明)，无需模型、GPU 或 API 密钥。

```sh
git clone https://github.com/purpyviolet/Protein-Folding-Skills.git
cd Protein-Folding-Skills
python examples/receipt-replay/replay.py
```

观察文件哈希：新文件校验失败时哈希不变，修正并通过后才改变；无法确认回执是否送达时，状态为 `pending`。

**2. 查看并安装。** 准备 Node.js，通过 [Skills CLI](https://github.com/vercel-labs/skills) 列出三个模块，再选择客户端安装：

```sh
npx skills add . --list
npx skills add .
```

**3. 检查运行条件。** 在新会话中确认 `mcp__bench` Python 工具和持久存储可用，再开始经过审查的无害评测任务：

```text
请列出当前会话可用的 Protein Folding Skills，检查评测环境是否提供
Python 工具以及能在多次调用间保留文件的 /work 目录。
只报告检查结果和缺少的条件，不启动任务。
```

要确认实际加载了哪些模块，可查客户端事件日志中各份 `SKILL.md` 的读取记录。如果只能看到可用模块清单，实际加载情况仍然未知。

<details>
<summary><strong>手动安装与评测配置</strong></summary>

将 `skills/` 下的三个子目录复制到客户端的技能目录，每份 `SKILL.md` 保留在自己的文件夹里。

复现工具从指定版本的上游文件恢复 41 道开发题。执行端、模型权重、参考结构和独立评分器需另行准备。

</details>

## 三个模块

| Skill | 帮助智能体做什么判断 | 运行时文件 |
| --- | --- | --- |
| [工作流与进度管理](skills/modular-folding-workflow/SKILL.md) | 哪些工作已经完成？什么时候可以替换已有提交？ | `state.json`、`model.pdb` |
| [候选结构比较](skills/torsion-domain-folding/SKILL.md) | 选定候选之前，应该比较哪些备选方案？ | `core.py`、`fold.py` |
| [全原子检查](skills/openmm-allatom-contract/SKILL.md) | 哪些本地检查没有通过？哪里需要重新处理？ | `side.py`、`refine.py`、`validate.py` |

表中的运行时文件由智能体在做题时创建。仓库里的三份 `SKILL.md` 提供指令和代码示例。

<details>
<summary><strong>示例：新候选未通过检查，原有提交怎么办？</strong></summary>

假设智能体已经保存了一份有效的 `model.pdb`。它把新候选另存为独立文件。若本地检查失败，原有提交保持不变，智能体可以依据失败报告修改新候选。只有独立评分器能读取参考结构并计算最终分数。

本地检查只提供启发式判断。在另外两种客户端的 71 份提交上离线回放时，4 份无效文件中有 3 份被示例检查器误放行。最终文件须由独立验收端核对序列、原子集合和格式。

</details>

## 评测结果

### Kimi K3.2 Flash

合作者评测了 [Dream-Folding-Bench CASP16](https://github.com/google-research/dream-folding-bench) 全部 53 道题，按 75 个评测单元等权汇总。胜、平、负分别表示加入 Skill 后得分更高、持平或更低的单元数。

| 指标 | 无 Skill | 有 Skill | 报告增量 | 配对标准误 | 胜 / 平 / 负 |
| --- | ---: | ---: | ---: | ---: | ---: |
| GDT_TS | 13.318 | 13.997 | +0.68 | 0.40 | 45 / 1 / 29 |
| TM-score | 0.1771 | 0.1883 | +0.0112 | 0.0039 | 45 / 0 / 30 |
| lDDT | 20.53% | 22.55% | +2.03 个百分点 | 0.39 个百分点 | 60 / 0 / 15 |

增量与配对标准误沿用合作者报告值。表中均值经过四舍五入，相减可能与报告增量略有出入。我们只收到汇总数据，未能按单元独立复算。

### Qwen4-35B-A3B

```sh
python evaluation/verify.py
python evaluation/report.py --official
```

只需 Python 3.11+。[41 道题单](evaluation/tasks.json) · [82 条首试记录](evaluation/results.csv) · [评测配置](evaluation/protocol.json) · [题目恢复、Docker 和其他底座](evaluation/README.zh-CN.md)

我们从 [Dream-Folding-Bench](https://github.com/google-research/dream-folding-bench) 的 53 道 CASP16 题中选取 **41 道作为开发集**，分两批比较无 Skill 和启用全部三个 Skill 时的首次尝试。两组均使用 **Qwen4-35B-A3B**、**Codex CLI 0.177.4** 和 `high` 推理强度。

日常安装后，客户端按需选择模块。本次实验中，两组都关闭了自动发现，有 Skill 组按[协议顺序](evaluation/protocol.json)将三个模块合并为一份开发者指令，一次性加载。

本次实验中，客户端的工具回执含题号和实验组别，对分数的影响未知。新实验请参阅[执行端隐私检查](evaluation/HOST.zh-CN.md)。

我们用 CASP16 官方参考重评了同一批提交。从[逐单元结果](evaluation/official.json)复算出的逐题均分与原先用 ElofssonLab 参考得到的结果一致。

[![每根柱子代表一道题启用 Skill 前后的 GDT_TS 分差。24 题提高，9 题下降，1 题持平。](assets/paired-results.svg)](assets/paired-results.svg)

| 同一批 34 道题 | 无 Skill | 启用全部三个 Skill | 变化 |
| --- | ---: | ---: | ---: |
| GDT_TS 均分 | 7.219 | **10.806** | +3.587 |
| TM-score 均分 | 0.1242 | **0.1484** | +0.0242 |
| 有效提交 | 23/34（67.6%） | **25/34（73.5%）** | +2 份 |
| 工具调用总次数 | 5,041 | **1,736** | −65.6% |
| 输出 token 总数 | 15,988,941 | **5,657,426** | −64.6% |

**按题计分与按单元计分。** 上表中 34 道配对题的权重相同。若按这批题的 50 个评分单元取平均，包含多个单元的题目权重就更大。此时，无 Skill 组的 GDT_TS 均分为 **7.6116**，有 Skill 组为 **12.7104（+5.0988）**。[查看评分协议](evaluation/README.zh-CN.md#论文协议)

**多出的两份有效提交来自哪里？** 7 道题从无 Skill 时缺交变为有 Skill 时有效提交；另有 5 道题原本提交有效，加入 Skill 后 3 道缺交、2 道未通过校验。

[![行是无 Skill 组，列是有 Skill 组。18 题双方有效，7 题仅有 Skill 组有效，5 题仅无 Skill 组有效，4 题双方均未有效提交。](assets/submission-outcomes.svg)](assets/submission-outcomes.svg)

**双方提交均有效的 18 道题中**，有 Skill 组的 GDT_TS 在 16 题上更高、2 题上更低，平均高出 **2.682 分**。其中 **14 道题**同时提分并减少了输出 token。

运行 `python evaluation/report.py --official --json` 可查看提交状态变化 `submission_transitions` 和同题提分降耗数 `wins_with_fewer_output_tokens`。后者按未舍入的逐题分数统计，分数持平或输出 token 不变均不计入。

<details>
<summary><strong>评分方法、缺交和工具回执</strong></summary>

| 首次尝试的结果 | 无 Skill | 有 Skill |
| --- | ---: | ---: |
| 有效提交 | 23 | 32 |
| 已交文件但未通过有效性检查 | 3 | 2 |
| 确认缺交 | 8 | 7 |
| 工具执行状态待核 | 7 | 0 |
| 合计 | 41 | 41 |

无 Skill 组有 7 题无法确认工具是否执行完毕。这 7 题在有 Skill 组均有效提交，配对时两边同时暂不计入。确认缺交按零分计入。已提交但未通过有效性检查的文件保留独立评分器给出的实际分数。每道题先对评分单元取平均，再对题目等权平均。

纳入评分的 34 对均自然结束，所有工具调用都有执行完成记录。不过，无 Skill 组有 147/5,041 次调用、有 Skill 组有 45/1,736 次调用，日志无法确认完整结果是否送达模型。这限制了我们对中间决策的解释，但不足以判定回执丢失。

</details>

## 评测基准引用

Zheng et al. (2026). *Dream-Folding-Bench: Can Coding Agents Fold Proteins on Their Own?*

[项目主页](https://zhengkid.github.io/dream-folding-bench/) · [论文（PDF）](https://github.com/google-research/dream-folding-bench/blob/9155eb6b33553d38b9bc377331c68e477ec54b61/paper/Dream_Fold_Bench.pdf) · [GitHub 仓库](https://github.com/google-research/dream-folding-bench)

<details>
<summary>Dream-Folding-Bench 的 BibTeX 引用</summary>

```bibtex
@misc{dreamfoldingbench2026,
  title        = {Dream-Folding-Bench: Can Coding Agents Fold Proteins on Their Own?},
  author       = {Zheng, Tong and Chen, Yanshuo and Wu, Xidong and Zhang, Zheng and Wei, Ruoqiao and Guo, Meiqi and Bao, Huiwen and Liu, Rui and Liu, Yisi and Su, Hance and Yu, Kelin and Wei, Tianxin and Qu, Guannan and Cheng, Xinwu and Huang, Heng},
  year         = {2026},
  howpublished = {\url{https://github.com/google-research/dream-folding-bench}},
  note         = {GitHub repository}
}
```

</details>

## 许可与致谢

本预览版尚未选定开源许可证。第三方材料沿用各自的许可条款。

项目采用 [Agent Skills 格式规范](https://agentskills.io/specification)。工作流图的视觉设计参考 Anthropic 的 [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)，首页编排参考 [Editable Design](https://github.com/yejy53/Editable-Design)。
