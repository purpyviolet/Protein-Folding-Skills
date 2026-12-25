# Protein Folding Skills

[![Agent Skills](https://img.shields.io/badge/Agent_Skills-3_modules-226852)](#skills)
[![Quick Start](https://img.shields.io/badge/Quick_Start-Installation-655B99)](#quick-start)
[![Evaluation](https://img.shields.io/badge/CASP16-34_paired_tasks-22647B)](#evaluation)
[![简体中文](https://img.shields.io/badge/README-简体中文-555555)](README.zh-CN.md)

**Three skills for coding agents working on closed-book protein folding benchmarks.**

> [!NOTE]
> **Research preview · Actively updated**
>
> This preview includes the three skills and an [offline evaluation kit](evaluation/README.md). You can recompute the published tables without a model. The inference host is separate. [Client privacy checks](evaluation/HOST.md) and comparisons across base models are still in progress.

**Preliminary results.** On 34 of 41 development tasks with paired scores, Qwen4-35B-A3B averaged **10.806 GDT_TS with the skills and 7.219 without**. The skills group made **65.6% fewer tool calls**. Seven pairs remain pending.

The historical client exposed task IDs and group labels in tool receipts. The effect is unknown. These figures describe the full instruction package on a development subset, not a blind test or an official leaderboard result. Do not reuse the historical client ZIP for anonymous comparisons.

[Reproduce the table](evaluation/README.md) · [Evaluate another model](evaluation/README.md#another-model) · [Explore the workflow](#overview) · [中文说明](README.zh-CN.md)

## Overview

One agent works across many tool calls. The workflow skill tracks what the agent has saved. The other two skills guide candidate comparison and local validation. The agent can revise a candidate without giving up its last valid submission.

[![How the three skills share a workspace and preserve the previous submission when a check fails.](assets/architecture.png)](assets/architecture.png)

## Quick Start

This repository contains the **instruction layer** and a [reproducibility kit](evaluation/README.md). You can inspect the skills or recompute the published table without a GPU. Running a benchmark task requires a separate host with the `mcp__bench` Python tool and a persistent `/work` directory.

**1. Inspect the collection** with Git, Node.js and the [Skills CLI](https://github.com/vercel-labs/skills):

```sh
git clone https://github.com/purpyviolet/Protein-Folding-Skills.git
cd Protein-Folding-Skills
npx skills add . --list
```

The command should list the three skills below. It does not run a model or start an evaluation.

**2. Install the skills** in your preferred client:

```sh
npx skills add .
```

**3. Check the host** before starting a reviewed, benign benchmark task. Example prompt:

```text
List the Protein Folding Skills available in this session.
Check whether the benchmark Python tool and a persistent /work directory
are available. Report any missing prerequisites without starting a task.
```

<details>
<summary><strong>Manual installation and evaluation setup</strong></summary>

Copy the three directories under `skills/` into the client's skill directory. Keep each `SKILL.md` in its own folder.

Installation makes the modules discoverable. In our evaluation, we disabled automatic discovery for both groups and supplied all three files together, in the order below, as developer instructions for the skills group. A client that loads only one module is running a different configuration.

The kit restores the 41 development inputs from a pinned upstream file. The benchmark host, model weights, reference structures and independent scorer are separate.

</details>

## Skills

| Skill | What it helps the agent decide | Working files |
| --- | --- | --- |
| [Workflow and checkpoints](skills/modular-folding-workflow/SKILL.md) | Which work is complete, and when can a new file replace the current submission? | `state.json`, `model.pdb` |
| [Candidate comparison](skills/torsion-domain-folding/SKILL.md) | Which alternatives should the agent compare before selecting a candidate? | `core.py`, `fold.py` |
| [All-atom validation](skills/openmm-allatom-contract/SKILL.md) | Which local checks failed, and what needs another pass? | `side.py`, `refine.py`, `validate.py` |

The agent creates these working files during a task. The repository ships the instructions and code examples in each `SKILL.md`.

<details>
<summary><strong>Example: a new candidate fails validation</strong></summary>

The agent has already saved a valid `model.pdb`. It writes the next candidate to a separate file. A local check fails, so the existing submission stays in place. The agent can use the failure report to revise the candidate. Only the independent evaluator sees the reference structure and computes the final score.

The local check is a heuristic, not an independent validity test. In an offline replay it accepted three of four invalid files among 71 submissions from two other clients. Require separate sequence, atom-set and format checks on the exact submitted file.

</details>

## Evaluation

```sh
python evaluation/verify.py
python evaluation/report.py --official
```

Python 3.11+ only. [41 tasks](evaluation/tasks.json) · [82 first attempts](evaluation/results.csv) · [Protocol](evaluation/protocol.json) · [Data, Docker and other models](evaluation/README.md)

We compared first attempts on **41 development tasks** from the [Dream-Folding-Bench](https://github.com/google-research/dream-folding-bench) CASP16 set. Both groups used **Qwen4-35B-A3B**, **Codex CLI 0.177.4** and `high` reasoning effort. We regraded the same submissions against the official CASP16 domain references. The [unit scores](evaluation/official.json) reproduce the original ElofssonLab-based task means.

[![GDT_TS increased on 24 tasks, decreased on 9 and stayed the same on 1. Each bar represents one paired task.](assets/paired-results.svg)](assets/paired-results.svg)

| Metric on the same 34 tasks | Without skills | With all three skills | Change |
| --- | ---: | ---: | ---: |
| Mean GDT_TS | 7.219 | **10.806** | +3.587 |
| Mean TM-score | 0.1242 | **0.1484** | +0.0242 |
| Valid submissions | 23/34 (67.6%) | **25/34 (73.5%)** | +2 |
| Tool calls | 5,041 | **1,736** | −65.6% |
| Output tokens | 15,988,941 | **5,657,426** | −64.6% |

**Weighting matters.** The table gives each task one vote. Giving each of the 50 paired evaluation units one vote instead yields GDT_TS **7.6116 → 12.7104 (+5.0988)**. This is the same development subset, not the paper's 53-task leaderboard. [Protocol differences and replay instructions](evaluation/README.md#paper-protocol).

**Did scores improve when both submissions were valid?** On those 18 tasks, the agent scored higher with skills on 16 and lower on 2. Mean GDT_TS rose by 2.682 points. This diagnostic subset excludes failures, so the main comparison retains all 34 scored pairs.

<details>
<summary><strong>Scoring, missing submissions and tool receipts</strong></summary>

| First-attempt outcome | Without skills | With skills |
| --- | ---: | ---: |
| Valid submission | 23 | 32 |
| Submitted but failed validation | 3 | 2 |
| Confirmed missing | 8 | 7 |
| Tool execution unresolved | 7 | 0 |
| Total | 41 | 41 |

Seven baseline attempts had unresolved tool execution. We set aside both sides of those pairs, including seven valid submissions with skills. Confirmed missing submissions score zero. For submitted files that failed validation, we retain the independent scorer's result. We average scoring units within each task and weight tasks equally.

All 34 scored pairs ended naturally. The broker recorded completed execution for every tool call in those pairs. It could not verify delivery of the full result to the model for 147 of 5,041 baseline calls and 45 of 1,736 calls with skills. These gaps limit conclusions about the agent's intermediate decisions. They do not establish that the results were lost.

The two groups ran in separate batches. These figures describe the full skill collection on a development subset, not an official leaderboard score, an unseen test set or a comparison of different base models.

</details>

## License and attribution

No open-source license has been selected for this preview. Third-party materials remain subject to their original terms.

The collection follows the [Agent Skills specification](https://agentskills.io/specification). The workflow diagram takes visual inspiration from Anthropic's [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents). The documentation layout draws on [Editable Design](https://github.com/yejy53/Editable-Design).
