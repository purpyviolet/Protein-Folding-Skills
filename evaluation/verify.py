"""Offline identity checks for the fixed development snapshot. No model calls."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PIN = "8ee9cf636a1d9afb2290239e70e60d76cefb59052379b699cc9d5b756dc841a5"
OFFICIAL_PIN = "3496805226e3dac46e65a4d03143b28b1aaba07c738e1631ace93ab6c471da16"
UPSTREAM = {
    "configs/paper_casp16.toml": "68ddb93110bded3dd98758f77d1908f271457080899bb38d8eb9993130212391",
    "dfbench/run.py": "ecd6e9555e78d35195a31f27129880fad9c3c22c30de70ac51153a02783abfba",
    "dfbench/scoring/pdbio.py": "e0c85c54973258cd3efb047186b63f6ed4a8934648af185f46605b80ff69f2ab",
    "dfbench/scoring/score.py": "edf454ba6e037624ffc93c29aa0770f3fc96efb8e58db9f9f72a722743c48aea",
    "dfbench/scoring/build.sh": "73616446823287e7e99db88cc814059566ae2faa98abeebb1394c64ea50f1eb6",
    "third_party/tmscore/TMscore.cpp": "02d24a35857b1076a432e97c4d63cad7993ac2cc6585a1b85a7c33031c84f8b1",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(data, expected, label):
    if digest(data) != expected:
        raise ValueError(f"{label}: SHA-256 mismatch")
    return data


def snapshot():
    config = json.loads(check((ROOT / "protocol.json").read_bytes(), PIN, "protocol"))
    tasks = json.loads(check((ROOT / "tasks.json").read_bytes(), config["tasks_sha256"], "tasks"))
    return config, tasks


def official_snapshot():
    return json.loads(check((ROOT / "official.json").read_bytes(), OFFICIAL_PIN, "official regrade"))


def upstream(root, config):
    for path, pin in UPSTREAM.items():
        check((root / path).read_bytes(), pin, path)
    dataset = (root / "datasets/casp16/set.json").read_bytes()
    return json.loads(check(dataset, config["dataset_sha256"], "set.json"))


def verify_skills(config):
    parts = ["# Benchmark Procedure Context\n\n"
             "Apply the following procedures when relevant to the assigned task. "
             "They add no tools, reference data, or permissions."]
    for name in config["skills"]:
        text = (ROOT.parent / "skills" / name / "SKILL.md").read_bytes().decode()
        parts.append(f"## Procedure: {name}\n\n{text}")
    text = "\n\n".join(parts) + "\n"
    check(text.encode(), config["instructions_sha256"], "instructions")
    return text


def restore(source, destination):
    config, tasks = snapshot()
    raw = check(source.read_bytes(), config["dataset_sha256"], "set.json")
    template = check((ROOT / "prompt.txt").read_bytes(), config["prompt_sha256"], "prompt").decode()
    selected = {r["target"]: r for r in json.loads(raw)["targets"] if r["target"] in tasks}
    cases = {}
    for key, task in tasks.items():
        item = selected[key]
        seq = item["sequence"]
        if len(seq) != task["length"] or [u["unit"] for u in item["units"]] != task["units"]:
            raise ValueError("Task metadata mismatch")
        question = template.replace("@SEQUENCE@", seq)
        cases[key] = dict(sequence=seq, prompt=question, prompt_sha256=digest(question.encode()),
                          sequence_sha256=digest(seq.encode()))
    encoded = (json.dumps(cases, indent=2) + "\n").encode()
    check(encoded, config["cases_sha256"], "development inputs")
    if destination.exists():
        check(destination.read_bytes(), config["cases_sha256"], str(destination))
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(encoded)
    print(f"Verified {len(cases)} inputs: {destination} ({digest(encoded)})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, help="Restore only the reviewed development inputs")
    parser.add_argument("--kit", type=Path, help="Historical two-arm client ZIP")
    parser.add_argument("--docker-archive", type=Path, help="Original CPU image archive")
    parser.add_argument("--official-archive", type=Path, help="Check the official regrade archive (hash only)")
    parser.add_argument("--upstream", type=Path, help="Check the upstream dataset, paper config and scoring sources")
    args = parser.parse_args()
    config, tasks = snapshot()
    official = official_snapshot()
    if official["archive_sha256"] != config["unused_official_archive_sha256"]:
        raise ValueError("Regrade archive differs from the historical pin")
    if args.upstream:
        data = upstream(args.upstream, config)
        units = sum(len(task["units"]) for task in data["targets"])
        print(f"Verified paper configuration, scoring sources and {len(data['targets'])} upstream tasks"
              f" ({units} units)")
        published = args.upstream / "results/published"
        print("Published runs directory:", "present" if published.is_dir() else "absent (separate data)")
    verify_skills(config)
    check((ROOT / "results.csv").read_bytes(), config["results_sha256"], "results")
    check((ROOT / "prompt.txt").read_bytes(), config["prompt_sha256"], "prompt")
    print(f"Verified snapshot: {len(tasks)} tasks, {sum(len(t['units']) for t in tasks.values())} units,"
          f" {len(config['skills'])} skills, prompt, first-attempt table and official regrade")
    for path, key in [(args.kit, "kit_sha256"), (args.docker_archive, "docker_archive_sha256"),
                      (args.official_archive, "unused_official_archive_sha256")]:
        if path:
            with path.open("rb") as f:
                if hashlib.file_digest(f, "sha256").hexdigest() != config[key]:
                    raise ValueError(f"{path}: SHA-256 mismatch")
            print(f"Verified {path.name}: {config[key]}")
    if args.dataset:
        restore(args.dataset, ROOT / "local/cases.json")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc))
