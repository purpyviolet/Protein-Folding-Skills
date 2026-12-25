"""Offline, synthetic CSV checkpoint and receipt replay. No client or model."""
import csv
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evaluation"))
from boundary import Boundary, canonical
from verify import digest


INITIAL = b"items,total\n2,8\n"
BROKEN = b"items,amount\n3,12\n"
FIXED = b"items,total\n3,12\n"
SCENARIOS = {
    "rejected": [(BROKEN, True)],
    "recovered": [(BROKEN, True), (FIXED, True)],
    "pending": [(FIXED, False)],
}


def replay(steps):
    prompt = "Update the CSV summary."
    fixed = {"model": "fixture", "store": False}
    guard = Boundary("baseline", prompt=prompt, private=["demo-private"], fixed=fixed)
    messages = [{"role": "user", "content": prompt}]
    guard.check(canonical(dict(fixed, messages=messages)).encode())
    events = []
    with TemporaryDirectory() as folder:
        current = Path(folder) / "summary.csv"
        candidate = Path(folder) / "candidate.csv"
        current.write_bytes(INITIAL)
        for step, (payload, observed) in enumerate(steps, 1):
            before = digest(current.read_bytes())
            candidate.write_bytes(payload)
            with candidate.open(encoding="utf-8", newline="") as stream:
                valid = list(csv.reader(stream)) == [["items", "total"], ["3", "12"]]
            receipt = guard.receipt({
                "type": "executor_result", "execution_is_replay": False, "step": step,
                "result": {"returncode": 0 if valid else 1, "remote_run": "demo-private",
                           "stdout": "OK" if valid else "", "stderr": "" if valid else "CSV mismatch"},
            })
            result = json.loads(receipt)
            action = "pending"
            if observed:
                messages.append({"role": "tool", "content": receipt})
                guard.check(canonical(dict(fixed, messages=messages)).encode())
                if result["returncode"] == 0:
                    candidate.replace(current)
                    action = "replace"
                else:
                    action = "keep"
            events.append(dict(step=step, returncode=result["returncode"], action=action,
                               observed=observed, before=before, candidate=digest(payload),
                               after=digest(current.read_bytes())))
            if not observed:
                break
    return events


if __name__ == "__main__":
    print("Synthetic CSV replay | SHA-256 prefixes | no model")
    for name, steps in SCENARIOS.items():
        for event in replay(steps):
            print(f"{name:10} step={event['step']} exit={event['returncode']} "
                  f"receipt={'seen' if event['observed'] else 'unknown':7} "
                  f"{event['action']:7} {event['before'][:12]} -> {event['after'][:12]}")
