# External host acceptance

[简体中文](HOST.zh-CN.md) · [Evaluation guide](README.md)

This repository contains frozen instructions, offline checks and reporting, **not** an inference client, executor or independent examiner. Do not reuse the old client ZIP for anonymous studies. Its regular, nonzero-exit and long receipts could expose the arm and target via the run name. Regrading does not change what a model received.

## Offline checks

Run from the repository root with Python 3.11+. No GPU, model, API key or network is required.

```sh
python evaluation/verify.py
python -m unittest discover -s evaluation -v
python evaluation/report.py --official
```

Expect 34/41 historical pairs, 50/75 units, 7 pending and `historical_nonanonymous`. Two optional tests skip without external files. Synthetic messages, grades and receipts do not certify an SDK or a live service.

| CASP16 coverage | Tasks | Units |
|---|---:|---:|
| Full inventory | 53 | 75 |
| Included development roster | 41 | 58 |
| Excluded | 10 | 13 |
| Sealed | 1 | 2 |
| Withheld from the historical queue | 1 | 2 |

Only the 41 development tasks are accepted. Outside-roster tasks are not queued, missing or zero-scored. This set informed development. Do not pool clients, versions or scopes, or claim an unseen or full-benchmark result.

## Request boundary

Test each actual client with a non-biological fixture and a mock endpoint before accepting a new configuration. [test_boundary.py](test_boundary.py) exercises three JSON shapes without launching any SDK. A provider that hides the final payload or server-side history cannot be certified by these checks.

**Raw client acceptance is still open.** Against a loopback mock, Codex CLI 0.177.4, Claude Code 2.1.353 and google-antigravity 0.1.24 added system or developer turns. With direct long output, the next request from the latter two did not contain the entire contiguous result. Extra context is not proof of a task leak.

In a separate synthetic check each client returned short handles in three runs. After receipt, the fixture reconstructed a conversation from a fixed question, checked actions and restored public results, then applied the three treatments locally. All nine projections passed, including nonzero exit and 64 KiB output. This does not show the clients sent those treatments. No model was involved. **Never set `boundary_ok` from a projection.**

Offline example, run inside `evaluation/`:

```python
from boundary import Boundary, canonical

fixed = {"model": "fixture", "store": False}
question = "Return the fixture result."
guard = Boundary("baseline", prompt=question, private=["private-job-canary"], fixed=fixed)
turns = [{"role": "user", "content": question}]
guard.check(canonical(dict(fixed, messages=turns)).encode())
original = {"type": "executor_result", "execution_is_replay": False,
            "result": {"returncode": 0, "stdout": "OK", "stderr": "",
                       "remote_run": "private-job-canary"}}
public = guard.receipt(original)
turns.append({"role": "tool", "content": public})
wire = guard.check(canonical(dict(fixed, messages=turns)).encode())
assert b"private-job-canary" not in wire
```

1. Create one `Boundary` per first attempt. Use the random `guard.session` for a fresh empty directory. Supply private run names, absolute paths and canaries in `private`. Isolate the roster, references, other sessions, results and logs. Disable extra tools, automatic discovery and shared memory.
2. Pre-register `fixed`: the exact top-level envelope except `input` or `messages`. Never derive it from the untrusted request. Vary only the text returned by `boundary.treatment(arm)`. Add nothing for `baseline`; for `workflow` and `skills` include the assigned text exactly once in plain top-level `instructions` or `system`. No extra developer turns.
3. Expose only the string from `receipt()` for completed results. It contains stdout, stderr, exit code and a random ID. Privately retain `guard.links` (public to original digests) and `guard.requests` (checked request digests). Verify actual bytes sent and completed replies separately. Never expose internal exceptions, file paths or journal digests.
4. After all transformations and long-result restoration, call `check(raw_bytes)` immediately before transmission. Send only the returned bytes unchanged. Require a stateless, append-only transcript, original question and exact ordered tool results. Truncation, compaction, rewritten history and server-side state are unsupported. Stop on errors and retain the attempt as pending.
5. This checks text and structure, not headers, provider-side prompts, hidden encodings or pretraining. Inspect actual permissions, mounts and transport separately. Repeat fixture checks after a client or model change. Keep credentials and raw reasoning out of shared records.

For offline long-output tests, `receipt(original, indirect=True)` issues a session-local handle. `restore(value)` accepts only known handles with limited timing wrappers and returns the original public text. Final checks reject unrestored handles and missing, duplicate or reordered receipts. Never discard other context to make a check pass.

## Configuration and evidence

Freeze one `config.json` per model. All keys below are required, with nonempty strings. For mutable hosted models, record the alias, observation time and limits on reproducibility. Effort labels are not comparable across providers by default. Archive the output of `python evaluation/evidence.py config.json` independently before collection.

```json
{
  "model": "fixture", "revision": "r1", "scoring": "mock-1",
  "client": "mock-client-1", "effort": "fixed", "sampling": "deterministic",
  "context": "fixture-only", "budget": "one mock call", "tool_image": "mock",
  "examiner": "mock-1", "references": "none", "host_revision": "mock-host-1"
}
```

Use the [CSV template](README.md#another-model). The private evidence JSON has exactly three keys: `config` (the object above), `csv_sha256` (final CSV bytes), `attempts` (82 first attempts for two arms or 123 for three, never repeated per unit). See [the executable example](test_evidence.py).

Register the repository commit, arm list and treatment digests separately. The config digest binds only common settings. The SHA-256 of UTF-8 `boundary.WORKFLOW` without a trailing newline is `dbe446be3ec0750870646d277e9bbc818580afa8fdce905a666de0f9214e7ea0`.

| Attempt fields | Source |
|---|---|
| `task`, `arm`, `attempt`, `outcome` | Same as CSV, integer attempt `1`. `session` is a unique 32-character lowercase hex string. |
| `config_sha256`, `cases_sha256`, `instructions_sha256` | Frozen digest, protocol inputs digest and instruction digest (`null` for baseline). |
| `boundary_ok`, `requests`, `delivered` | For settled attempts: `true`, checked request count and verified tool deliveries. Require complete delivery. Unknown execution or incomplete evidence stays pending, with blank scores. |
| `journal_sha256`, `examiner_sha256` | Actual hashes of the private transport journal and independent examiner receipt for settled attempts. |
| `submission_sha256`, `examined_sha256`, `checks` | Submitted bytes must match examined bytes. Require independent Boolean `sequence`, `atom_set`, `format` checks and all checks passing for `valid`. Never substitute a Skill's local `PASS`. |
| `absent_confirmed` | `true` only for confirmed absence. Omit file hashes and checks then. Never use for unstarted or unknown work. |

```sh
python evaluation/report.py comparison.csv --evidence evidence.json --config-sha256 PRE_REGISTERED_DIGEST --json
```

`declarations_only` means internal consistency, not independent authentication of a service, file contents or logs. Digests are not signatures. Keep original records for external inspection. CSV alone is labeled `unverified_external_csv`. Historical results retain their original policy.
