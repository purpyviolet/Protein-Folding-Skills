"""Recompute paired first-attempt metrics from previously graded task scores."""
import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path
from statistics import mean

from verify import ROOT, check, snapshot

ARMS = ("baseline", "skills")
COUNTS = ("calls", "unknown", "unacknowledged", "output_tokens")
FIELDS = ["model", "revision", "scoring", "task", "arm", "attempt", "outcome",
          "gdt_ts", "tm_score", *COUNTS]


def template(path, model, revision, scoring, tasks):
    if not all(s.strip() and not s.lstrip().startswith(("=", "+", "-", "@"))
               for s in (model, revision, scoring)):
        raise ValueError("Specify plain model, revision and scoring labels")
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        for task in tasks:
            for arm in ARMS:
                writer.writerow(dict(model=model, revision=revision, scoring=scoring,
                                     task=task, arm=arm, attempt=1))


def parse(raw, tasks):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    if reader.fieldnames != FIELDS:
        raise ValueError("Expected the exact template header")
    rows = {task: {} for task in tasks}
    identities = set()
    for row in reader:
        task, arm, outcome = row["task"], row["arm"], row["outcome"]
        if None in row or None in row.values() or task not in tasks or arm not in ARMS:
            raise ValueError(f"Malformed or unplanned row {reader.line_num}")
        identity = tuple(row[k].strip() for k in ("model", "revision", "scoring"))
        identities.add(identity)
        if not all(identity) or len(identities) != 1:
            raise ValueError("Use one model, revision and scoring protocol per file")
        if arm in rows[task] or row["attempt"] != "1":
            raise ValueError(f"{task}/{arm}: expected a unique first attempt")
        if outcome not in ("valid", "invalid", "missing", "pending"):
            raise ValueError(f"{task}/{arm}: missing or invalid outcome")
        for k in COUNTS:
            row[k] = int(row[k])
        if min(row[k] for k in COUNTS) < 0 or max(row["unknown"], row["unacknowledged"]) > row["calls"]:
            raise ValueError(f"{task}/{arm}: inconsistent usage counts")
        if row["unknown"] and outcome != "pending":
            raise ValueError(f"{task}/{arm}: unresolved execution requires pending")
        for metric, limit in (("gdt_ts", 100), ("tm_score", 1)):
            if outcome == "pending":
                if row[metric]:
                    raise ValueError("Leave pending scores blank")
            else:
                score = float(row[metric])
                if not 0 <= score <= limit or (outcome == "missing" and score != 0):
                    raise ValueError(f"{task}/{arm}: invalid {metric}")
                row[metric] = score
        rows[task][arm] = row
    if any(len(pair) != 2 for pair in rows.values()):
        raise ValueError("Incomplete roster: supply every planned first attempt")
    return identities.pop(), rows


def summarize(identity, rows, tasks):
    paired = {k: pair for k, pair in rows.items() if all(r["outcome"] != "pending" for r in pair.values())}
    valid = [pair for pair in paired.values() if all(r["outcome"] == "valid" for r in pair.values())]

    def changes(pairs):
        values = [p["skills"]["gdt_ts"] - p["baseline"]["gdt_ts"] for p in pairs]
        return dict(n=len(values), delta_gdt_ts=mean(values) if values else None,
                    wins=sum(x > 0 for x in values), losses=sum(x < 0 for x in values), ties=values.count(0))

    result = dict(model=identity[0], revision=identity[1], scoring=identity[2],
                  tasks=len(tasks), pending=sorted(rows.keys() - paired.keys()),
                  paired_units=sum(len(tasks[k]["units"]) for k in paired),
                  paired=changes(paired.values()), both_valid=changes(valid))
    for arm in ARMS:
        items = [p[arm] for p in paired.values()]
        result[arm] = dict(all_outcomes=dict(Counter(p[arm]["outcome"] for p in rows.values())),
                           valid=sum(r["outcome"] == "valid" for r in items),
                           **{k: mean(r[k] for r in items) if items else None for k in ("gdt_ts", "tm_score")},
                           **{k: sum(r[k] for r in items) for k in COUNTS})
    return result


def display(result):
    n = result["paired"]["n"]
    print(f"{result['model']} ({result['revision']}) | {result['scoring']}")
    print(f"{n}/{result['tasks']} paired, {result['paired_units']} units, {len(result['pending'])} pending")
    if not n:
        return
    a, b = (result[k] for k in ARMS)
    print("Metric                 Baseline        Skills        Change")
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
            print(f"{key}: {d['wins']} wins, {d['losses']} losses, {d['ties']} ties;"
                  f" GDT_TS {d['delta_gdt_ts']:+.3f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", type=Path, help="Another model's independently scored CSV")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--template", type=Path, help="Create a new, empty paired CSV")
    parser.add_argument("--model")
    parser.add_argument("--revision")
    parser.add_argument("--scoring")
    args = parser.parse_args()
    config, tasks = snapshot()
    if args.template:
        if args.csv or args.json or not args.model or not args.revision or not args.scoring:
            parser.error("Use --template with --model, --revision and --scoring only")
        return template(args.template, args.model, args.revision, args.scoring, tasks)
    if args.model or args.revision or args.scoring:
        parser.error("Model metadata belongs in the CSV")
    raw = args.csv.read_bytes() if args.csv else check(
        (ROOT / "results.csv").read_bytes(), config["results_sha256"], "results")
    identity, rows = parse(raw, tasks)
    result = summarize(identity, rows, tasks)
    if args.json:
        print(json.dumps(result, indent=2, allow_nan=False))
    else:
        display(result)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error) as exc:
        raise SystemExit(str(exc))
