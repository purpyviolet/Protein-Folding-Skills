# Protein Folding Skills

[简体中文](README.zh-CN.md)

Protein Folding Skills is a collection of three [Agent Skills](https://agentskills.io/specification) for closed-book protein folding benchmarks. They help a coding agent track work across tool calls, compare candidate structures and check a submission before replacing the previous file.

![One agent uses the workflow skill to coordinate candidate comparison and validation. Failed checks return to the workflow.](assets/architecture.png)

## Skills

| Skill | Responsibility |
| --- | --- |
| [`modular-folding-workflow`](skills/modular-folding-workflow/SKILL.md) | Tracks progress and preserves the last accepted submission across tool calls. |
| [`torsion-domain-folding`](skills/torsion-domain-folding/SKILL.md) | Guides the agent in comparing alternative candidate structures. |
| [`openmm-allatom-contract`](skills/openmm-allatom-contract/SKILL.md) | Describes local checks on the final file and how to report failures. |

Each skill has its own `SKILL.md` with a `name` and `description`. In the evaluation, one agent received all three files as a single instruction set. Codex CLI managed tool calls in both conditions. The independent evaluator had access to reference structures only after submission.

## Installation

Clone the repository with an account that has access:

```sh
git clone https://github.com/purpyviolet/Protein-Folding-Skills.git
cd Protein-Folding-Skills
```

To inspect the collection with the [Skills CLI](https://github.com/vercel-labs/skills) and choose which skills to install:

```sh
npx skills add . --list
npx skills add .
```

Alternatively, copy the three directories under `skills/` into your client's skill directory, keeping each `SKILL.md` inside its own folder.

## Compatibility

The collection is intended for reviewed, benign benchmark tasks. The workflow assumes a benchmark host with the `mcp__bench` Python tool and a persistent `/work` directory. This repository does not include the host, model weights, tasks, reference data or scorer. Installing the skills enables discovery. It does not automatically load all three together as in the evaluation.

## Example

Suppose the agent has already saved a valid submission. A new candidate fails a local check. The agent keeps the original `model.pdb` and records the failed check. A later candidate can replace the original only after passing validation. The agent never sees the reference score.

## Evaluation

We compared first attempts by Qwen4-35B-A3B with and without the collection, using Codex CLI 0.177.4 and the same reasoning effort (`high`). The development subset comprised 41 [Dream-Folding-Bench](https://github.com/google-research/dream-folding-bench) CASP16 tasks. We used [ElofssonLab's CASP16](https://github.com/ElofssonLab/CASP16) references for independent scoring.

| Metric on 34 paired tasks | Without skills | With skills |
| --- | ---: | ---: |
| Mean GDT_TS | 7.219 | 10.806 |
| Mean TM-score | 0.1242 | 0.1484 |
| Valid submissions | 23/34 (67.6%) | 25/34 (73.5%) |
| Tool calls | 5,041 | 1,736 |
| Output tokens | 15,988,941 | 5,657,426 |

GDT_TS increased on 24 tasks, decreased on 9 and stayed the same on 1. Both conditions produced valid submissions on 18 tasks. Within that subset, the agent scored higher with the collection on 16 tasks.

Confirmed missing submissions count as zero. Seven baseline attempts lacked conclusive tool receipts, so those pairs remain pending. Scores average the evaluation units within each task, then weight tasks equally. These development results measure the collection as a whole, not individual skills or performance on the full leaderboard.

## References

- [Agent Skills specification](https://agentskills.io/specification)
- [Building effective agents](https://www.anthropic.com/research/building-effective-agents), the visual reference for the workflow diagram
