# Reproducing the development comparison

[简体中文](README.zh-CN.md) · [Project](../README.md)

Run commands from the repository root. Python 3.11+ and the standard library suffice except for the optional Linux examiner.

| Goal | What you need |
| --- | --- |
| Recompute the README numbers | This checkout only |
| Recreate the original 41 inputs | This checkout and the pinned upstream `set.json` |
| Compare another base model | Two or three independently graded first attempts per task, one per arm |
| [Replay the archived grades](#examiner-replay) | Both original return ZIPs, references and the pinned Linux examiner |
| Rerun inference | Separate client kit, CPU tool image and model server. These are not bundled. |
| [Check the paper setup](#paper-protocol) | Pinned upstream checkout; the authors' run records are separate |

## Recompute the table

```sh
python evaluation/verify.py
python evaluation/report.py
python evaluation/report.py --official
python evaluation/report.py --official --json
python -m unittest discover -s evaluation -v
```

`verify.py` checks the protocol, task list, prompt, combined instructions and both score snapshots. `report.py` reads [82 first attempts](results.csv) from the [original ElofssonLab comparison](https://github.com/ElofssonLab/CASP16/tree/b52476c64fc8fa6a6eb26516cbf4da8ad046bd3a). `--official` instead aggregates [108 Qwen unit grades](official.json) from the same submissions regraded with official references, checks the resulting task means against the first table, and reuses its outcomes and usage. Neither command runs inference or the scorer. The historical Codex row is context only, not a matched treatment arm.

| Same 34 pairs, 7 pending | GDT_TS baseline / skills | TM-score baseline / skills |
| --- | ---: | ---: |
| Equal weight per task (34) | 7.219 / 10.806 | 0.1242 / 0.1484 |
| Equal weight per unit (50) | 7.6116 / 12.7104 | 0.119694 / 0.159822 |

Expect 24 wins, 9 losses and 1 tie by task. The 108 grades include 50 baseline and 58 skills units. Only the 50 shared units count on each side. Optional tests use `DFB_SET_JSON` and `DFB_OFFICIAL_ARCHIVE` pointing to the pinned files.

### Docker replay

```sh
docker build -f evaluation/Dockerfile -t pfs-audit .
docker run --rm --network none --read-only pfs-audit
docker run --rm --network none --read-only --tmpfs /tmp pfs-audit python -m unittest discover -s evaluation -v
```

The first build needs access to the pinned Python base image. This CPU image recomputes the numeric report without a model, credentials or raw data. It is **not** the historical tool image. The [build context](../.dockerignore) excludes `evaluation/local/`.

## Paper protocol

Use a separate checkout of the [upstream revision](https://github.com/google-research/dream-folding-bench/tree/9155eb6b33553d38b9bc377331c68e477ec54b61) to check the paper configuration, source files and dataset without starting a run:

```sh
git clone -c core.autocrlf=false https://github.com/google-research/dream-folding-bench.git ../dfb-paper
git -C ../dfb-paper switch --detach 9155eb6b33553d38b9bc377331c68e477ec54b61
python evaluation/verify.py --upstream ../dfb-paper
```

| | [Paper configuration](https://github.com/google-research/dream-folding-bench/blob/9155eb6b33553d38b9bc377331c68e477ec54b61/configs/paper_casp16.toml) | [This experiment](protocol.json) |
| --- | --- | --- |
| Scope | 53 tasks, 75 units; open and closed book | 41 tasks, 58 units; closed book |
| Budget | 180 min, one core per task | One core, 120 s per tool call, no overall time or action cap |
| Codex client | GPT-6.2 Sol, `max` | Qwen4-35B-A3B, `high`, CLI 0.177.4 |
| Aggregation | Unit mean, then mean and SD over three runs | First attempt per arm, 34 paired tasks / 50 units |
| Failures | Missing or invalid submissions score zero under upstream rules | Missing scores zero; keep returned grades for local validation failures; unresolved pairs pending |

The upstream README describes `./dfb leaderboard results/published --evaluator geometry,physics` for aggregating the authors' runs. **The pinned Git tree does not contain `results/published/`.** Only use that command from the upstream checkout if the matching run records have been supplied separately. The check reports directory presence, not completeness. Official reference structures cannot substitute for the authors' run records.

## Restore the inputs

[tasks.json](tasks.json) records exactly the 41 reviewed development tasks (58 scoring units) from the collaborator handoff. The full upstream collection has 53 tasks. We distribute the roster and [original question template](prompt.txt), not a copy of the full dataset. Obtain the unchanged upstream file under its terms:

```sh
mkdir -p evaluation/local
curl -fL https://raw.githubusercontent.com/google-research/dream-folding-bench/9155eb6b33553d38b9bc377331c68e477ec54b61/datasets/casp16/set.json -o evaluation/local/set.json
python evaluation/verify.py --dataset evaluation/local/set.json
```

An existing file works offline. Only the reviewed subset is restored to `evaluation/local/cases.json`. The expected SHA-256 is `630d03ae1fbf03e488bf2362c60d2253b204da95da5c04bedee3da0297381b3c`. A different input or existing output fails verification. Keep this directory private. Give the model only its current question, never the repository, roster, scores, reference files, identifiers or hashes.

## Another model

**Read the [host contract](HOST.md) first.** The historical clients returned task IDs and arm names in `remote_run`. Do not use them for anonymous runs. The new checks need integration at the external host. The repository is not a model runner. `--official` selects reference grades; it does not certify anonymity or leaderboard coverage.

The full inventory is 53 tasks / 75 units. This development roster contains 41 / 58; 12 / 17 are outside the roster (10 excluded, one sealed, one withheld). Outside-roster tasks are neither missing submissions nor pending attempts. The report shows both planned and paired coverage. Do not relabel these as full-benchmark results.

Create a blank 116-row sheet (58 units × two arms) for **one** checkpoint and scoring protocol. Omit `--by-unit` for 82 task rows.

```sh
python evaluation/report.py --template comparison.csv --by-unit --model example-model --revision checkpoint-1 --scoring my-examiner-1
```

Before collecting scores, freeze the model revision, client, effort, sampling, context, tool budget, image, task list and examiner for both arms. Disable automatic skill discovery in both. `baseline` has no added instructions; `skills` uses all three modules as developer instructions in [protocol order](protocol.json). The original Qwen client pins the model and parsers; editing a model name does not adapt that client. Use a compatible external host. Record configuration differences separately and do not pool runs with different reference sets.

Fill the sheet with the external examiner's first-attempt results. `python evaluation/report.py comparison.csv --json` is an **unverified CSV preview**. Use [the evidence check](HOST.md) for new handoffs. It checks consistency of the declarations, not the external service itself.

| Field | Contract |
| --- | --- |
| `outcome` | `valid` or `invalid`: keep actual grades. `missing`: confirmed absent, both scores zero. `pending`: unresolved execution or scoring, both scores empty. |
| `gdt_ts`, `tm_score` | Raw unit scores, or unrounded task means in the task format. Ranges: [0, 100] and [0, 1]. |
| `calls`, `unknown`, `unacknowledged`, `output_tokens` | Nonnegative task totals. Repeat the same counts and outcome for all units of a task in each arm; usage is counted once. Any unknown execution requires `pending`. Unverified delivery alone does not establish execution failure. |

Never select the best attempt. A pending arm excludes all arms of that task from paired metrics, not from the outcome counts. Unfinished rows are not confirmed missing submissions. For comparisons across models, check the paired task IDs, not just the counts.

### Optional three-arm comparison

For a new study, pre-register a third arm, `workflow`. Its [fixed text](boundary.py) covers planning, checking feedback, checkpoints, recovery and delivery checks. It is not the full Skill with one component removed. The contrast with `skills` compares two instruction packages; it cannot isolate the effect of domain knowledge. Use a separate sheet for each model and client combination, with common budgets and scoring across arms. No historical third arm exists.

```sh
python evaluation/report.py --three-arm --template triple.csv --by-unit --model example-model --revision checkpoint-1 --scoring my-examiner-1
# After independent scoring and evidence collection
python evaluation/report.py --three-arm triple.csv --evidence evidence.json --config-sha256 PRE_REGISTERED_DIGEST --json
```

Expect 174 unit rows or 123 first attempts without `--by-unit`. Unverified delivery requires `pending` here. `common_contrasts` computes all three GDT_TS differences on the same settled triplets, including missing and invalid submissions. `paired` and `unit_mean.*.delta` still denote skills minus baseline; `all_valid` restricts that secondary contrast to triplets with three valid submissions. Reporting never starts inference.

## Historical tool image

The historical client ZIP and CPU tool image were separate transfers. If you have those files, verify their contents by digest before loading anything:

```sh
python evaluation/verify.py --kit /path/to/client.zip --docker-archive /path/to/image.tar.gz
docker load -i /path/to/image.tar.gz
docker image inspect dfb-pilot:20261210-clean-v1 --format '{{.Id}}'
```

Compare the exact ID to `image_id` in [protocol.json](protocol.json), not just the tag. This is the offline CPU tool environment, not a model server. The original build copied a prepared dependency tree and a local helper. A Dockerfile alone would not recreate those inputs. A rebuilt image needs a new identity and its own matched baseline.

## Examiner replay

For custodians of the **original two Qwen ZIPs** only. Keep the [official CASP16 archive](https://predictioncenter.org/download_area/CASP16/targets/casp16.targets_monomer_trimmed2domains.tgz) and both returns outside the model environment. Use the original bytes, not repacked files. `unused_official_archive_sha256` refers to the original run; the later regrade uses that exact archive. The [snapshot](official.json) pins the selected members, normalized references and submissions.

```sh
python evaluation/verify.py --official-archive /private/domains.tgz
python evaluation/regrade.py --baseline /private/baseline.zip --skills /private/skills.zip --references /private/domains.tgz --check-only
```

The first command checks the archive hash only. The second verifies the 58 selected references and original submissions without importing the examiner. For scoring, use a trusted Linux checkout as above with the original `dfbench/scoring/bin/TMscore` executable matching `tmscore_binary_sha256` in [protocol.json](protocol.json). This binary is not in the Git checkout; an arbitrary rebuild may differ. The verified environment used Python 3.12.16, NumPy 2.5.5 and SciPy 1.18.1.

```sh
python -B evaluation/regrade.py --baseline /private/baseline.zip --skills /private/skills.zip --references /private/domains.tgz --upstream ../dfb-paper
```

Expect `scored: true`, 75 attempts including 15 confirmed missing, 7 pending, and `matched_unit_grades: 108`. A hash mismatch or any GDT_TS or TM-score disagreement stops replay. No new model submissions are accepted here; use the CSV workflow for external experiments.
