# Protein Folding Skills

[![Agent Skills](https://img.shields.io/badge/Agent_Skills-3_modules-226852)](#三个模块)
[![快速开始](https://img.shields.io/badge/快速开始-安装-655B99)](#快速开始)
[![评测](https://img.shields.io/badge/CASP16-34_道配对题-22647B)](#评测结果)
[![English](https://img.shields.io/badge/README-English-555555)](README.md)

**面向蛋白质折叠闭卷评测的三个编程智能体技能。**

> [!NOTE]
> **研究预览版 · 持续更新中**
>
> 本版提供三个 Skill 和[离线评测工具](evaluation/README.zh-CN.md)，无需模型即可复算已发布的表格。推理执行端需另行准备。[客户端隐私验收](evaluation/HOST.zh-CN.md)和跨底座对照仍在推进。

**初步结果。** 41 道开发题中，34 道有配对成绩，另有 7 道待核。在这 34 道题上，Qwen4-35B-A3B 有、无 Skill 的 **GDT_TS 均分分别为 10.806 和 7.219**，有 Skill 组的工具调用次数**减少了 65.6%**。

本次实验中，客户端的工具回执含题号和实验组别，对分数的影响未知。新实验请参阅[执行端隐私检查](evaluation/HOST.zh-CN.md)。

[复算结果](evaluation/README.zh-CN.md) · [换底座做对照](evaluation/README.zh-CN.md#换底座) · [工作流程](#工作流程) · [English](README.md)

## 工作流程

同一个智能体需要跨多次工具调用完成一道题。工作流模块记录进度，另外两个模块分别帮助它比较候选结构、检查提交文件。即使新候选未通过检查，智能体也能保留上一份有效提交。

[![三个模块共享工作目录。检查失败时，智能体保留原有提交并记录失败原因。](assets/architecture.zh-CN.png)](assets/architecture.zh-CN.png)

## 快速开始

本仓库提供 **Harness 的指令层**和[复现工具](evaluation/README.zh-CN.md)。安装 Skill 和复算首页结果都不需要 GPU。运行评测任务则需要独立的执行环境，提供 `mcp__bench` Python 工具和可跨调用保留文件的 `/work` 目录。

**1. 查看模块。** 准备 Git 和 Node.js，通过 [Skills CLI](https://github.com/vercel-labs/skills) 列出三个 Skill：

```sh
git clone https://github.com/purpyviolet/Protein-Folding-Skills.git
cd Protein-Folding-Skills
npx skills add . --list
```

这一步只检查模块能否被发现，不调用模型，也不启动评测。

**2. 安装。** 选择要安装的模块和客户端：

```sh
npx skills add .
```

**3. 检查运行条件。** 在开始经过审查的无害评测任务之前，可以先向智能体提问：

```text
请列出当前会话可用的 Protein Folding Skills，检查评测环境是否提供
Python 工具以及能在多次调用间保留文件的 /work 目录。
只报告检查结果和缺少的条件，不启动任务。
```

<details>
<summary><strong>手动安装与评测配置</strong></summary>

将 `skills/` 下的三个子目录复制到客户端的技能目录，每份 `SKILL.md` 保留在自己的文件夹里。

安装后，客户端可以发现这三个模块。实际评测时，两组都关闭自动发现，实验组按下表顺序将三份文件合并为一份开发者指令。如果客户端只加载其中一个模块，配置就与本次评测不同。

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

```sh
python evaluation/verify.py
python evaluation/report.py --official
```

只需 Python 3.11+。[41 道题单](evaluation/tasks.json) · [82 条首试记录](evaluation/results.csv) · [评测配置](evaluation/protocol.json) · [题目恢复、Docker 和其他底座](evaluation/README.zh-CN.md)

我们从 [Dream-Folding-Bench](https://github.com/google-research/dream-folding-bench) 的 53 道 CASP16 题中选取 **41 道作为开发集**，分两批比较无 Skill 和启用全部三个 Skill 时的首次尝试。两组均使用 **Qwen4-35B-A3B**、**Codex CLI 0.177.4** 和 `high` 推理强度。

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

**双方提交均有效的 18 道题中**，有 Skill 组的 GDT_TS 在 16 题上更高、2 题上更低，平均高出 **2.682 分**。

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
