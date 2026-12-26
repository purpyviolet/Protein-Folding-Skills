# Protein Folding Skills

[![Agent Skills](https://img.shields.io/badge/Agent_Skills-3_modules-226852)](#skills)
[![Quick Start](https://img.shields.io/badge/Quick_Start-Installation-655B99)](#quick-start)
[![Evaluation](https://img.shields.io/badge/CASP16-Qwen_and_Kimi-22647B)](#evaluation)
[![简体中文](https://img.shields.io/badge/README-简体中文-555555)](README.zh-CN.md)

**Three skills for coding agents working on closed-book protein folding benchmarks.**

[Structure comparisons](evaluation/structures.md) · [Quick start](#quick-start) · [Kimi results](#kimi-k32-flash) · [Recompute Qwen results](#qwen4-35b-a3b) · [Evaluate another model](evaluation/README.md#another-model)

**Research preview.** On 34 of 41 development tasks with paired scores, Qwen4-35B-A3B averaged **10.806 GDT_TS with the skills and 7.219 without**. On 21 of those 34 tasks, it scored higher and used fewer output tokens. Seven pairs remain pending.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/structures/domain-context.png">
  <img src="assets/structures/domain-context.gif" alt="T1239v1 predictions without and with skills beside the CASP16 reference. The highlighted domain has two long helices in the skills prediction and the reference. Task GDT_TS rises from 12.46 to 23.27; domain 4 rises from 19.70 to 44.70.">
</picture>

**Figure 1. Local agreement and global differences on T1239v1.** **a**, The two final predictions and the experimental reference, with domain 4 in color. The domains still differ in their relative positions. **b**, A closer view of residues 402–467. The prediction with skills shows two long helices connected at one end, as in the reference. The camera rotates around fixed structures. This example had the largest task-level gain among the 18 pairs with two valid submissions.

[High-resolution still](assets/structures/domain-context.png) · [All four domains](evaluation/structures.md#one-target-four-domains) · [All 18 pairs](evaluation/structures.md#paired-predictions)

## Overview

One agent works across many tool calls. The workflow skill tracks what the agent has saved. The other two skills guide candidate comparison and local validation. The agent can revise a candidate without giving up its last valid submission.

[![How the three skills share a workspace and preserve the previous submission when a check fails.](assets/architecture.png)](assets/architecture.png)

## Quick Start

The offline examples require Python 3.11+. New runs require an [inference host](evaluation/HOST.md). Client checks and cross-model comparisons are in progress.

**1. Replay a failed update.** Clone the repository and run the [synthetic CSV example](examples/receipt-replay/README.md). No model, GPU or API key is needed.

```sh
git clone https://github.com/purpyviolet/Protein-Folding-Skills.git
cd Protein-Folding-Skills
python examples/receipt-replay/replay.py
```

Watch the file hash: a rejected update preserves it, a verified correction changes it, and an unconfirmed receipt leaves the decision `pending`.

**2. Inspect and install.** With Node.js and the [Skills CLI](https://github.com/vercel-labs/skills), list the three modules, then choose a client:

```sh
npx skills add . --list
npx skills add .
```

**3. Check the host.** In a new session, check for the `mcp__bench` Python tool and persistent storage before starting a reviewed, benign task:

```text
List the Protein Folding Skills available in this session.
Check whether the benchmark Python tool and a persistent /work directory
are available. Report any missing prerequisites without starting a task.
```

To check activation, look for reads of each `SKILL.md` in the client's event log. If the client only lists available modules, activation remains unknown.

<details>
<summary><strong>Manual installation and evaluation setup</strong></summary>

Copy the three directories under `skills/` into the client's skill directory. Keep each `SKILL.md` in its own folder.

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

### Kimi K3.2 Flash

Our collaborators evaluated all 53 [Dream-Folding-Bench CASP16](https://github.com/google-research/dream-folding-bench) targets, weighting the 75 evaluation units equally. Wins, ties and losses count units where the score with skills was higher, equal or lower, respectively.

| Metric | Without skills | With skills | Reported change | Paired SE | Wins / ties / losses |
| --- | ---: | ---: | ---: | ---: | ---: |
| GDT_TS | 13.318 | 13.997 | +0.68 | 0.40 | 45 / 1 / 29 |
| TM-score | 0.1771 | 0.1883 | +0.0112 | 0.0039 | 45 / 0 / 30 |
| lDDT | 20.53% | 22.55% | +2.03 pp | 0.39 pp | 60 / 0 / 15 |

The table preserves the collaborators' reported changes and paired standard errors (SE). Differences between rounded means may vary slightly from the reported changes. Only aggregates were available, so we could not independently recompute these results.

### Qwen4-35B-A3B

```sh
python evaluation/verify.py
python evaluation/report.py --official
```

Python 3.11+ only. [41 tasks](evaluation/tasks.json) · [82 first attempts](evaluation/results.csv) · [Protocol](evaluation/protocol.json) · [Data, Docker and other models](evaluation/README.md)

We selected **41 of the 53 CASP16 tasks** in [Dream-Folding-Bench](https://github.com/google-research/dream-folding-bench) for development. We compared first attempts with and without all three skills in separate batches, using **Qwen4-35B-A3B**, **Codex CLI 0.177.4** and `high` reasoning effort for both.

Installation lets the client choose which skills to load. In the experiment, both groups had automatic discovery disabled. The skills group received all three modules together, in [protocol order](evaluation/protocol.json), as developer instructions.

The client used in this study included task IDs and group labels in tool receipts. Their effect on scores is unknown. For new comparisons, follow the [host privacy checks](evaluation/HOST.md).

We regraded the same submissions against the official CASP16 domain references. The [unit scores](evaluation/official.json) reproduce the original ElofssonLab-based task means.

[![GDT_TS increased on 24 tasks, decreased on 9 and stayed the same on 1. Each bar represents one paired task.](assets/paired-results.svg)](assets/paired-results.svg)

| Metric on the same 34 tasks | Without skills | With all three skills | Change |
| --- | ---: | ---: | ---: |
| Mean GDT_TS | 7.219 | **10.806** | +3.587 |
| Mean TM-score | 0.1242 | **0.1484** | +0.0242 |
| Valid submissions | 23/34 (67.6%) | **25/34 (73.5%)** | +2 |
| Tool calls | 5,041 | **1,736** | −65.6% |
| Output tokens | 15,988,941 | **5,657,426** | −64.6% |

**Scoring by task or by unit.** The table weights the 34 paired tasks equally. Averaging over their 50 evaluation units instead gives multi-unit tasks more weight. By unit, mean GDT_TS was **7.6116 without skills and 12.7104 with skills (+5.0988)**. [Scoring protocol](evaluation/README.md#paper-protocol)

**Where did the two extra valid submissions come from?** Seven tasks had a missing submission without skills and a valid one with skills. Five had a valid baseline but no valid submission with skills: three were missing and two failed validation.

[![Submission outcomes by task: 18 valid in both groups, 7 only with skills, 5 only without and 4 in neither.](assets/submission-outcomes.svg)](assets/submission-outcomes.svg)

**Both submissions passed validation on 18 tasks.** GDT_TS was higher with skills on 16 and lower on 2, with a mean difference of **+2.682**. On **14/18**, the higher score came with fewer output tokens.

Run `python evaluation/report.py --official --json` for `submission_transitions` and `wins_with_fewer_output_tokens`. The latter counts tasks where both comparisons are strict, before rounding.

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

</details>

## Benchmark citation

Zheng et al. (2026). *Dream-Folding-Bench: Can Coding Agents Fold Proteins on Their Own?*

[Project page](https://zhengkid.github.io/dream-folding-bench/) · [Paper (PDF)](https://github.com/google-research/dream-folding-bench/blob/9155eb6b33553d38b9bc377331c68e477ec54b61/paper/Dream_Fold_Bench.pdf) · [GitHub repository](https://github.com/google-research/dream-folding-bench)

<details>
<summary>BibTeX for Dream-Folding-Bench</summary>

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

## License and attribution

No open-source license has been selected for this preview. Third-party materials remain subject to their original terms.

The collection follows the [Agent Skills specification](https://agentskills.io/specification). The workflow diagram takes visual inspiration from Anthropic's [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents). The documentation layout draws on [Editable Design](https://github.com/yejy53/Editable-Design).
