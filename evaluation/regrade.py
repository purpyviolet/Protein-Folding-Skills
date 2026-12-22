"""Examiner-only replay of the two sealed Qwen returns. Never launches a model."""
import argparse
import io
import json
import os
from pathlib import Path
import sys
import tarfile
from tempfile import TemporaryDirectory
import zipfile

from verify import check, digest, official_snapshot, snapshot, upstream


def references(path, official):
    """Read only pinned regular members, including the resolved historical aliases."""
    raw = path.read_bytes()
    refs = official["references"]
    if digest(raw) == official["selected_zip_sha256"]:
        # The original offline examiner received this exact restricted subset.
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            for unit, spec in refs.items():
                yield unit, check(z.read(unit + ".pdb"), spec["sha256"], unit)
        return
    check(raw, official["archive_sha256"], "CASP16 reference archive")
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        index = {entry.name: entry for entry in archive}
        if len(index) != len(archive.getmembers()):
            raise ValueError("Duplicate archive path")
        for unit, spec in refs.items():
            alias = index[unit + ".pdb"]
            entry = index[spec["source"]]
            if alias is not entry and not (alias.islnk() and alias.linkname == entry.name):
                raise ValueError(f"{unit}: alias mismatch")
            if not entry.isfile() or entry.size != spec["bytes"]:
                raise ValueError(f"{unit}: not the expected regular file")
            with archive.extractfile(entry) as f:
                yield unit, check(f.read(entry.size), spec["sha256"], unit)


def submissions(archives, config, official):
    """Validate the original archive and the exact submitted bytes before scoring."""
    for arm, path in archives.items():
        raw = check(path.read_bytes(), config["return_sha256"][arm], arm)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            for task, attempts in official["rows"].items():
                record = attempts[arm]
                if record is None:
                    continue
                expected = record["submission_sha256"]
                data = None
                if expected is not None:
                    prefix = "native" if arm == "baseline" else "v5"
                    data = check(z.read(f"{prefix}/{task}/model.pdb"), expected, f"{task}/{arm}")
                yield task, arm, data


def normalize(pdbio, path, raw, task, unit, expected):
    path.write_bytes(raw)
    residues = [r for r in pdbio.read_pdb(path)
                if not r["icode"] and any(lo <= r["resnum"] <= hi for lo, hi in unit["ranges"])
                and any(a[0] == "CA" for a in r["atoms"])]
    name = unit["unit"]
    if len(residues) != unit["residues"]:
        raise ValueError(f"{name}: reference length mismatch")
    remarks = [f"CASP16 {task} evaluation unit {name} ranges "
               + ",".join(f"{lo}-{hi}" for lo, hi in unit["ranges"]),
               f"source: casp_domain ({name}.pdb)"]
    pdbio.write_pdb(residues, path, chain=" ", remarks=remarks)
    check(path.read_bytes(), expected, name)


def replay(root, config, official, tasks, raw_refs, attempts, tmp):
    source = root.resolve(strict=True)
    dataset = upstream(source, config)
    binary = source / "dfbench/scoring/bin/TMscore"
    check(binary.read_bytes(), config["tmscore_binary_sha256"], "Historical TMscore binary")
    if not os.access(binary, os.X_OK):
        raise ValueError("TMscore binary is not executable")
    sys.path.insert(0, str(source))
    from dfbench import run
    from dfbench.scoring import pdbio, score
    for module in (run, pdbio, score):
        if Path(module.__file__).resolve() != source / (module.__name__.replace(".", "/") + ".py"):
            raise ValueError("Unexpected scorer import")
    if Path(score.TMSCORE_BIN).resolve() != binary.resolve():
        raise ValueError("Unexpected TMscore path")
    records = {}
    for task in dataset["targets"]:
        key = task["target"]
        if key not in tasks:
            continue
        if [u["unit"] for u in task["units"]] != tasks[key]["units"]:
            raise ValueError("Task assignments changed")
        record = dict(target=key, numbering=task["numbering"], units=[])
        for unit in task["units"]:
            name = unit["unit"]
            path = tmp / (name + ".pdb")
            normalize(pdbio, path, raw_refs[name], key, unit, official["references"][name]["normalized_sha256"])
            record["units"].append(dict(unit=name, ranges=unit["ranges"], reference_path=str(path)))
        records[key] = record
    count = matches = 0
    for key, arm, payload in attempts:
        # A missing submission must never inherit the previous attempt's file.
        model = None
        if payload is not None:
            model = tmp / f"{key}.{arm}.pdb"
            model.write_bytes(payload)
        result = run.score_for_a_run(str(model) if model else None, records[key],
                                     str(tmp / f"{key}.{arm}.renumbered.pdb"))
        expected = official["rows"][key][arm]["units"]
        if result.keys() != expected.keys():
            raise ValueError("Incomplete scoring receipt")
        for name, metrics in result.items():
            if metrics.get("error") or [metrics["GDT_TS"], metrics["TM_score"]] != expected[name]:
                raise ValueError(f"{key}/{arm}/{name}: grading error or disagreement")
            matches += 1
        count += 1
    return dict(attempts=count, matched_unit_grades=matches)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--skills", required=True, type=Path)
    parser.add_argument("--references", required=True, type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-only", action="store_true", help="No upstream imports or scoring")
    mode.add_argument("--upstream", type=Path, help="Trusted, pinned Linux checkout with the original TMscore binary")
    args = parser.parse_args()
    config, tasks = snapshot()
    official = official_snapshot()
    refs = dict(references(args.references, official))
    attempts = list(submissions({"baseline": args.baseline, "skills": args.skills}, config, official))
    report = dict(references=len(refs), attempts=len(attempts), pending=2 * len(tasks) - len(attempts),
                  confirmed_missing=sum(data is None for _, _, data in attempts), scored=False)
    if args.upstream:
        os.environ.update(CUDA_VISIBLE_DEVICES="", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
                          MKL_NUM_THREADS="1")
        with TemporaryDirectory() as folder:
            report.update(replay(args.upstream, config, official, tasks, refs, attempts, Path(folder)))
        report["scored"] = True
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ImportError, OSError, ValueError, KeyError) as exc:
        raise SystemExit(str(exc))
