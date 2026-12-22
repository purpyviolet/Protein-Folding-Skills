# Reproducing the development comparison

[简体中文](README.zh-CN.md) · [Project](../README.md)

Run these commands at the repository root with Python 3.11+. No pip packages are needed.

| Goal | What you need |
| --- | --- |
| Recompute the README numbers | This checkout only |
| Recreate the original 41 inputs | This checkout and the pinned upstream `set.json` |
| Compare another base model | Two independently graded first attempts per task, one per arm |
| Rerun inference or grade structures | External host, model and separate examiner. These are not bundled. |

## Recompute the table

```sh
python evaluation/verify.py
python evaluation/report.py
python evaluation/report.py --json
python -m unittest discover -s evaluation -v
```

`verify.py` checks the protocol, task list, prompt, combined skill instructions and score file. `report.py` reads [82 task-level records](results.csv), not precomputed means. Expect 34 paired tasks (50 units), 7 pending pairs, GDT_TS 7.219 vs 10.806, and 24 wins, 9 losses, 1 tie. This recomputes aggregates, not the underlying structure grades. The optional input test requires `DFB_SET_JSON` pointing to the pinned file.

## Restore the inputs

[tasks.json](tasks.json) records exactly the 41 reviewed development tasks (58 scoring units) from the collaborator handoff. The full upstream collection has 53 tasks. We distribute the roster and [original question template](prompt.txt), not a copy of the full dataset. Obtain the unchanged upstream file under its terms:

```sh
mkdir -p evaluation/local
curl -fL https://raw.githubusercontent.com/google-research/dream-folding-bench/9155eb6b33553d38b9bc377331c68e477ec54b61/datasets/casp16/set.json -o evaluation/local/set.json
python evaluation/verify.py --dataset evaluation/local/set.json
```

An existing file works offline. Only the reviewed subset is restored to `evaluation/local/cases.json`. The expected SHA-256 is `630d03ae1fbf03e488bf2362c60d2253b204da95da5c04bedee3da0297381b3c`. A different input or existing output fails verification. Keep this directory private. Give the model only its current question, never the repository, roster, scores, reference files, identifiers or hashes.

## Another model

Create a blank 82-row sheet for **one** checkpoint and scoring protocol:

```sh
python evaluation/report.py --template comparison.csv --model example-model --revision checkpoint-1 --scoring my-examiner-1
```

Before collecting scores, freeze the model revision, client, effort, sampling, context, tool budget, image, task list and examiner for both arms. Disable automatic skill discovery in both. `baseline` has no added instructions; `skills` uses all three modules as developer instructions in [protocol order](protocol.json). The original Qwen client pins the model and parsers; editing a model name does not adapt that client. Use a compatible external host. Record configuration differences separately and do not pool runs with different reference sets.

Fill the sheet with the external examiner's first-attempt results, then run `python evaluation/report.py comparison.csv --json`. The tool validates the declared identities and row coverage, not the external service or its receipts.

| Field | Contract |
| --- | --- |
| `outcome` | `valid` or `invalid`: keep actual grades. `missing`: confirmed absent, both scores zero. `pending`: unresolved execution or scoring, both scores empty. |
| `gdt_ts`, `tm_score` | Unrounded **task** means over its listed units, in [0, 100] and [0, 1]. Tasks get equal weight. |
| `calls`, `unknown`, `unacknowledged`, `output_tokens` | Nonnegative counts. Any unknown execution requires `pending`. Unverified delivery alone does not establish execution failure. |

Never select the best attempt. A pending arm excludes both sides of that pair from paired metrics, not from the outcome counts. Unfinished rows are not confirmed missing submissions. For comparisons across models, check the paired task IDs, not just the counts.

## Docker and provenance

The historical client ZIP and CPU tool image were separate transfers. If you have those files, verify their contents by digest before loading anything:

```sh
python evaluation/verify.py --kit /path/to/client.zip --docker-archive /path/to/image.tar.gz
docker load -i /path/to/image.tar.gz
docker image inspect dfb-pilot:20261210-clean-v1 --format '{{.Id}}'
```

Compare the exact ID to `image_id` in [protocol.json](protocol.json), not just the tag. This is the offline CPU tool environment, not a model server. The original build copied a prepared dependency tree and a local helper. A Dockerfile alone would not recreate those inputs. A rebuilt image needs a new identity and its own matched baseline.

**Reference sets:** the reported comparison used [ElofssonLab at a fixed revision](https://github.com/ElofssonLab/CASP16/tree/b52476c64fc8fa6a6eb26516cbf4da8ad046bd3a), protocol `elofsson-development-batch-v3`. The [official CASP16 domain archive](https://predictioncenter.org/download_area/CASP16/targets/casp16.targets_monomer_trimmed2domains.tgz) is a separate examiner input. Its SHA-256 was verified against the old pin. `python evaluation/verify.py --official-archive /path/to/archive.tgz` checks bytes only. A new grading pass would be a separate result, not a replacement for this table.
