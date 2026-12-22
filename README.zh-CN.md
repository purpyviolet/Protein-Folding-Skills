# Protein Folding Skills

[English](README.md)

Protein Folding Skills 是一套面向蛋白质折叠闭卷评测的 [Agent Skills](https://agentskills.io/specification)。三个模块帮助同一个编程智能体在多次工具调用之间保存进度、比较候选结构，并在替换原有提交前检查新文件。

![工作流模块协调候选比较和提交检查。检查未通过时，智能体保留已有提交并记录原因。](assets/architecture.zh-CN.png)

## 模块

| Skill | 职责 |
| --- | --- |
| [`modular-folding-workflow`](skills/modular-folding-workflow/SKILL.md) | 记录任务进度，在多次工具调用之间保留上一次通过检查的提交。 |
| [`torsion-domain-folding`](skills/torsion-domain-folding/SKILL.md) | 指导智能体比较不同的候选结构。 |
| [`openmm-allatom-contract`](skills/openmm-allatom-contract/SKILL.md) | 说明提交文件需要通过哪些本地检查，以及如何反馈失败原因。 |

每个模块都有独立的 `SKILL.md`，包含 `name` 和 `description`。评测时，系统将三份指令合并交给同一个智能体。两组都由 Codex CLI 管理工具调用，只有独立评分器在提交后读取参考结构。

## 安装

使用有访问权限的账号克隆仓库：

```sh
git clone https://github.com/purpyviolet/Protein-Folding-Skills.git
cd Protein-Folding-Skills
```

通过 [Skills CLI](https://github.com/vercel-labs/skills) 查看模块列表，再选择要安装的模块：

```sh
npx skills add . --list
npx skills add .
```

也可以将 `skills/` 下的三个子目录复制到客户端的技能目录。每份 `SKILL.md` 都应保留在各自的子目录中。

## 运行环境

这套指令用于经过审查的无害评测任务。工作流依赖评测环境提供的 `mcp__bench` Python 工具和持久化的 `/work` 目录。仓库不包含执行环境、模型权重、题目、参考数据或评分器。安装后客户端可以发现这些模块，但不一定会像评测时那样同时加载三份指令。

## 示例

假设智能体已经保存了一份有效提交，新候选未通过本地检查。此时，智能体保留原来的 `model.pdb`，记录失败原因。后续候选通过检查后，才可替换已有文件。整个过程中，智能体看不到参考分。

## 评测

两组均使用 Qwen4-35B-A3B、Codex CLI 0.177.4 和 `high` 推理强度，比较启用与禁用整套指令时的首次尝试。开发集包含 [Dream-Folding-Bench](https://github.com/google-research/dream-folding-bench) 的 41 道 CASP16 题，独立评分采用 [ElofssonLab 的 CASP16 参考数据](https://github.com/ElofssonLab/CASP16)。

| 34 道配对题的指标 | 无 Skill | 有 Skill |
| --- | ---: | ---: |
| GDT_TS 均分 | 7.219 | 10.806 |
| TM-score 均分 | 0.1242 | 0.1484 |
| 有效提交 | 23/34（67.6%） | 25/34（73.5%） |
| 工具调用总次数 | 5,041 | 1,736 |
| 输出 token 总数 | 15,988,941 | 5,657,426 |

启用指令集后，24 题的 GDT_TS 提高，9 题下降，1 题持平。在两组均有效提交的 18 题中，有 Skill 组在 16 题上得分更高。

确认缺交的题目按零分计入。无 Skill 组另有 7 题的工具回执不完整，整对保留为待核状态。评分先在每道题内对评分单元取平均，再按题等权平均。结果只反映整套指令在开发子集上的表现，不能据此判断单个模块的贡献或官方全榜成绩。

## 参考资料

- [Agent Skills 格式规范](https://agentskills.io/specification)
- [Building effective agents](https://www.anthropic.com/research/building-effective-agents)，工作流图的视觉参考
