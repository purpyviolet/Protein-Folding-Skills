"""Recompute paired first-attempt metrics from previously graded task scores."""
import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path
from statistics import mean

import evidence
from units import METRICS, historical, reconcile, task_mean, weighted
from verify import ROOT, check, digest, official_snapshot, snapshot

ARMS = ("baseline", "skills")
THREE = ("baseline", "workflow", "skills")
COUNTS = ("calls", "unknown", "unacknowledged", "output_tokens")
FIELDS = ["model", "revision", "scoring", "task", "arm", "attempt", "outcome",
          "gdt_ts", "tm_score", *COUNTS]


def template(path, model, revision, scoring, tasks, by_unit=False, arms=ARMS):
    if not all(s.strip() and not s.lstrip().startswith(("=", "+", "-", "@"))
               for s in (model, revision, scoring)):
        raise ValueError("Specify plain model, revision and scoring labels")
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS + (["unit"] if by_unit else []), lineterminator="\n")
        writer.writeheader()
        for task in tasks:
            for arm in arms:
                row = dict(model=model, revision=revision, scoring=scoring, task=task, arm=arm, attempt=1)
                if by_unit:
                    for unit in tasks[task]["units"]:
                        writer.writerow(dict(row, unit=unit))
                else:
                    writer.writerow(row)


def parse(raw, tasks, arms=ARMS):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    by_unit = reader.fieldnames == FIELDS + ["unit"]
    if not by_unit and reader.fieldnames != FIELDS:
        raise ValueError("Expected the exact template header")
    rows = {task: {} for task in tasks}
    identities = set()
    for row in reader:
        task, arm, outcome = row["task"], row["arm"], row["outcome"]
        if None in row or None in row.values() or task not in tasks or arm not in arms:
            raise ValueError(f"Malformed or unplanned row {reader.line_num}")
        identity = tuple(row[k].strip() for k in ("model", "revision", "scoring"))
        identities.add(identity)
        if not all(identity) or len(identities) != 1:
            raise ValueError("Use one model, revision and scoring protocol per file")
        if (not by_unit and arm in rows[task]) or row["attempt"] != "1":
            raise ValueError(f"{task}/{arm}: expected a unique first attempt")
        if outcome not in ("valid", "invalid", "missing", "pending"):
            raise ValueError(f"{task}/{arm}: missing or invalid outcome")
        for k in COUNTS:
            row[k] = int(row[k])
        if min(row[k] for k in COUNTS) < 0 or max(row["unknown"], row["unacknowledged"]) > row["calls"]:
            raise ValueError(f"{task}/{arm}: inconsistent usage counts")
        if row["unknown"] and outcome != "pending":
            raise ValueError(f"{task}/{arm}: unresolved execution requires pending")
        if arms == THREE and row["unacknowledged"] and outcome != "pending":
            raise ValueError(f"{task}/{arm}: unresolved delivery requires pending")
        for metric, limit in (("gdt_ts", 100), ("tm_score", 1)):
            if outcome == "pending":
                if row[metric]:
                    raise ValueError("Leave pending scores blank")
            else:
                score = float(row[metric])
                if not 0 <= score <= limit or (outcome == "missing" and score != 0):
                    raise ValueError(f"{task}/{arm}: invalid {metric}")
                row[metric] = score
        if by_unit:
            name = row.pop("unit")
            values = [row.pop(k) for k in METRICS]
            metadata, grades = rows[task].setdefault(arm, (row, {}))
            if name not in tasks[task]["units"] or name in grades or row != metadata:
                raise ValueError(f"{task}/{arm}: inconsistent, duplicate or unknown unit")
            grades[name] = values
        else:
            rows[task][arm] = row
    if any(set(pair) != set(arms) for pair in rows.values()):
        raise ValueError("Incomplete roster: supply every planned first attempt")
    if by_unit:
        for task, pair in rows.items():
            for arm, (metadata, grades) in pair.items():
                if set(grades) != set(tasks[task]["units"]):
                    raise ValueError(f"{task}/{arm}: incomplete unit set")
                if metadata["outcome"] != "pending":
                    metadata.update(task_mean(grades, tasks[task]["units"]))
                pair[arm] = metadata
    return identities.pop(), rows


def summarize(identity, rows, tasks, arms=ARMS):
    paired = {k: pair for k, pair in rows.items() if all(r["outcome"] != "pending" for r in pair.values())}
    valid = [pair for pair in paired.values() if all(r["outcome"] == "valid" for r in pair.values())]

    def changes(pairs, first="baseline", second="skills"):
        values = [p[second]["gdt_ts"] - p[first]["gdt_ts"] for p in pairs]
        fewer = [p[second]["output_tokens"] < p[first]["output_tokens"] for p in pairs]
        return dict(n=len(values), delta_gdt_ts=mean(values) if values else None,
                    fewer_output_tokens=sum(fewer),
                    wins_with_fewer_output_tokens=sum(x > 0 and saved for x, saved in zip(values, fewer)),
                    wins=sum(x > 0 for x in values), losses=sum(x < 0 for x in values), ties=values.count(0))

    transitions = Counter(f"{p['baseline']['outcome']}_to_{p['skills']['outcome']}" for p in paired.values())
    result = dict(model=identity[0], revision=identity[1], scoring=identity[2],
                  tasks=len(tasks), pending=sorted(rows.keys() - paired.keys()),
                  planned_units=sum(len(task["units"]) for task in tasks.values()),
                  paired_units=sum(len(tasks[k]["units"]) for k in paired),
                  submission_transitions=dict(sorted(transitions.items())),
                  paired=changes(paired.values()), both_valid=changes(valid))
    if arms == THREE:
        result["common_contrasts"] = {
            f"{b}_minus_{a}": changes(paired.values(), a, b)
            for a, b in (("baseline", "workflow"), ("workflow", "skills"), ("baseline", "skills"))
        }
        result["all_valid"] = result.pop("both_valid")
    for arm in arms:
        items = [p[arm] for p in paired.values()]
        result[arm] = dict(all_outcomes=dict(Counter(p[arm]["outcome"] for p in rows.values())),
                           valid=sum(r["outcome"] == "valid" for r in items),
                           **{k: mean(r[k] for r in items) if items else None for k in ("gdt_ts", "tm_score")},
                           **{k: sum(r[k] for r in items) for k in COUNTS})
    result["unit_mean"] = {}
    for metric in METRICS:
        means = {arm: weighted(paired, tasks, arm, metric) if paired else None for arm in arms}
        means["delta"] = means["skills"] - means["baseline"] if paired else None
        result["unit_mean"][metric] = means
    return result


def published(config, tasks, official):
    raw = check((ROOT / "results.csv").read_bytes(), config["results_sha256"], "results")
    identity, rows = parse(raw, tasks)
    if identity != (config["model"], config["revision"], config["scoring"]):
        raise ValueError("Unexpected experiment identity")
    if not official:
        return summarize(identity, rows, tasks)
    evidence = official_snapshot()
    count = reconcile(evidence, tasks, rows)
    result = summarize((*identity[:2], evidence["protocol"]), rows, tasks)
    result["verified_qwen_unit_grades"] = count
    result["historical_codex"] = historical(evidence, tasks, set(tasks) - set(result["pending"]))
    return result


def display(result):
    n = result["paired"]["n"]
    print(f"{result['model']} ({result['revision']}) | {result['scoring']}")
    group = "complete triplets" if "common_contrasts" in result else "paired"
    print(f"{n}/{result['tasks']} {group}, {result['paired_units']} units, {len(result['pending'])} pending")
    if "scope" in result:
        print(f"{result['scope']} | paired coverage: {n}/53 tasks, {result['paired_units']}/75 units"
              f" | {result['evidence']['verification']}")
    if not n:
        return
    print("Submissions (baseline to skills):",
          ", ".join(f"{k}={v}" for k, v in result["submission_transitions"].items()))
    if "common_contrasts" in result:
        for arm in THREE:
            r = result[arm]
            print(f"{arm}: GDT_TS {r['gdt_ts']:.3f}, TM-score {r['tm_score']:.4f}, "
                  f"valid {r['valid']}/{n}, calls {r['calls']}, output tokens {r['output_tokens']}")
        for label, row in result["common_contrasts"].items():
            print(f"{label}: GDT_TS {row['delta_gdt_ts']:+.3f} ({n} complete triplets);"
                  f" higher GDT_TS and fewer output tokens {row['wins_with_fewer_output_tokens']}/{n}")
        return
    a, b = (result[k] for k in ARMS)
    print("Task metrics           Baseline        Skills        Change")
    for k, digits in (("gdt_ts", 3), ("tm_score", 4), ("valid", 0), ("calls", 0),
                      ("output_tokens", 0), ("unacknowledged", 0)):
        diff = b[k] - a[k]
        change = f"{diff:+.{digits}f}"
        if k in ("calls", "output_tokens") and a[k]:
            change = f"{diff / a[k]:+.1%}"
        print(f"{k:18}{a[k]:>13,.{digits}f}{b[k]:>14,.{digits}f}{change:>14}")
    for key in ("paired", "both_valid"):
        d = result[key]
        if d["n"]:
            print(f"{key}: W/L/T {d['wins']}/{d['losses']}/{d['ties']};"
                  f" GDT_TS {d['delta_gdt_ts']:+.3f};"
                  f" higher GDT_TS and fewer output tokens {d['wins_with_fewer_output_tokens']}/{d['n']}")
    print("Unit means             Baseline        Skills        Change")
    for metric, row in result["unit_mean"].items():
        print(f"{metric:18}{row['baseline']:>13.4f}{row['skills']:>14.4f}{row['delta']:>+14.4f}")
    if "historical_codex" in result:
        codex = result["historical_codex"]["gdt_ts"]
        print(f"Historical Codex (descriptive only): GDT_TS {codex['task_mean']:.4f} / task,"
              f" {codex['unit_mean']:.4f} / unit")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", type=Path, help="Another model's independently scored CSV")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--official", action="store_true", help="Recompute from the pinned official-reference regrade")
    parser.add_argument("--by-unit", action="store_true", help="Create one template row per evaluation unit")
    parser.add_argument("--three-arm", action="store_true", help="External baseline/workflow/skills comparison")
    parser.add_argument("--template", type=Path, help="Create a new, empty paired CSV")
    parser.add_argument("--model")
    parser.add_argument("--revision")
    parser.add_argument("--scoring")
    parser.add_argument("--evidence", type=Path, help="Private examiner and host declarations for external CSV")
    parser.add_argument("--config-sha256", help="Digest of the pre-registered common configuration")
    args = parser.parse_args()
    config, tasks = snapshot()
    arms = THREE if args.three_arm else ARMS
    if args.three_arm and not (args.template or args.csv):
        parser.error("No three-arm historical study. Supply an external CSV or --template")
    if bool(args.evidence) != bool(args.config_sha256) or (args.evidence and not args.csv):
        parser.error("Supply --evidence and --config-sha256 together with an external CSV")
    if args.official and (args.csv or args.template):
        parser.error("--official is only for the bundled historical regrade")
    if args.by_unit and not args.template:
        parser.error("--by-unit is a template option; input CSV format is detected automatically")
    if args.template:
        if args.csv or args.json or not args.model or not args.revision or not args.scoring:
            parser.error("Use --template with --model, --revision and --scoring only")
        return template(args.template, args.model, args.revision, args.scoring, tasks, args.by_unit, arms)
    if args.model or args.revision or args.scoring:
        parser.error("Model metadata belongs in the CSV")
    if args.csv:
        raw = args.csv.read_bytes()
        identity, rows = parse(raw, tasks, arms)
        result = summarize(identity, rows, tasks, arms)
        result["evidence"] = (evidence.validate(args.evidence.read_bytes(), args.config_sha256,
                                                identity, rows, digest(raw))
                              if args.evidence else {"verification": "unverified_external_csv"})
    else:
        result = published(config, tasks, args.official)
        result["evidence"] = {"verification": "historical_nonanonymous"}
    result["scope"] = "CASP16 development subset"
    result["coverage"] = {"benchmark_tasks": 53, "benchmark_units": 75,
                          "outside_roster_tasks": 53 - result["tasks"],
                          "outside_roster_units": 75 - result["planned_units"],
                          "paired_tasks": result["paired"]["n"], "paired_units": result["paired_units"]}
    if args.json:
        print(json.dumps(result, indent=2, allow_nan=False))
    else:
        display(result)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error) as exc:
        raise SystemExit(str(exc))
