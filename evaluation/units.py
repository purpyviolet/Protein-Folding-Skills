"""Validate the pinned unit grades and aggregate only complete first-attempt pairs."""
import math
from statistics import mean

METRICS = ("gdt_ts", "tm_score")


def task_mean(units, expected):
    if set(units) != set(expected) or not units:
        raise ValueError("Missing or unexpected evaluation unit")
    for values in units.values():
        if len(values) != 2 or any(type(v) not in (float, int) or not 0 <= v <= limit
                                   for v, limit in zip(values, (100, 1))):
            raise ValueError("Invalid unit grade")
    return {metric: mean(v[i] for v in units.values()) for i, metric in enumerate(METRICS)}


def weighted(paired, tasks, arm, metric):
    # Each row is an unrounded task mean over exactly its assigned units.
    return mean(pair[arm][metric] for task, pair in paired.items() for _ in tasks[task]["units"])


def reconcile(official, tasks, rows):
    """Check every Qwen task, including the scored counterpart of a pending arm."""
    if official["rows"].keys() != tasks.keys() or official["unit_fields"] != list(METRICS):
        raise ValueError("Regrade scope mismatch")
    if set(official["references"]) != {u for task in tasks.values() for u in task["units"]}:
        raise ValueError("Reference coverage mismatch")
    checked = 0
    for task, attempts in rows.items():
        for arm, row in attempts.items():
            record = official["rows"][task][arm]
            if row["outcome"] == "pending":
                if record is not None:
                    raise ValueError("Pending attempt has grades")
                continue
            if record is None or (record["submission_sha256"] is None) != (row["outcome"] == "missing"):
                raise ValueError("Submission status mismatch")
            scores = task_mean(record["units"], tasks[task]["units"])
            for key, value in scores.items():
                if not math.isclose(value, row[key], abs_tol=1e-10, rel_tol=0):
                    raise ValueError(f"{task}/{arm}: regrade differs on {key}")
            row.update(scores)
            checked += len(record["units"])
    return checked


def historical(official, tasks, paired):
    """Keep the historical Codex cohort out of the paired treatment effect."""
    values = []
    for task in tasks:
        units = official["rows"][task]["historical_codex"]["units"]
        scores = task_mean(units, tasks[task]["units"])
        if task in paired:
            values.append((scores, len(units)))
    return {m: {"task_mean": mean(v[m] for v, _ in values),
                "unit_mean": mean(v[m] for v, n in values for _ in range(n))}
            for m in METRICS}
