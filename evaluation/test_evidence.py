import contextlib
import csv
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import evidence
import report
from boundary import WORKFLOW
from verify import digest, snapshot


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.config = {k: "demo" for k in evidence.CONFIG}
        self.pin = evidence.fingerprint(self.config)
        self.identity = ("demo",) * 3
        self.protocol, self.tasks = snapshot()
        self.rows = {"example": {arm: dict(outcome="valid", calls=1, unacknowledged=0)
                                 for arm in report.ARMS}}
        self.data = dict(config=self.config, csv_sha256="c" * 64,
                         attempts=[self.record("example", arm, i) for i, arm in enumerate(report.ARMS)])
        self.base, self.skills = self.data["attempts"]

    def record(self, task, arm, index):
        return dict(task=task, arm=arm, session=f"{index:032x}", attempt=1, config_sha256=self.pin,
                    cases_sha256=self.protocol["cases_sha256"], delivered=1, boundary_ok=True, requests=2,
                    instructions_sha256={"skills": self.protocol["instructions_sha256"], "baseline": None,
                                         "workflow": digest(WORKFLOW.encode())}[arm],
                    outcome="valid", submission_sha256="a"*64, examined_sha256="a"*64,
                    journal_sha256="b"*64, examiner_sha256="c"*64,
                    checks=dict(sequence=True, atom_set=True, format=True))

    def validate(self):
        return evidence.validate(json.dumps(self.data), self.pin, self.identity, self.rows, "c"*64)

    def test_mismatch_and_duplicate(self):
        for edit in (dict(config_sha256="bad"), dict(session=self.base["session"]), dict(arm="baseline"),
                     dict(boundary_ok=False), dict(requests=0), dict(requests=1), dict(attempt=2), dict(delivered=0),
                     dict(journal_sha256=""), dict(examined_sha256="e"*64), dict(instructions_sha256=None),
                     dict(cases_sha256="other"), dict(checks=dict(sequence=True))):
            with self.subTest(change=edit), patch.dict(self.skills, edit), self.assertRaises(ValueError):
                self.validate()
        with patch.dict(self.config, client="different"), self.assertRaises(ValueError):
            self.validate()
        with patch.dict(self.data, csv_sha256="new"), self.assertRaises(ValueError):
            self.validate()
        self.data["attempts"].pop()
        with self.assertRaises(ValueError):
            self.validate()

    def test_independent_rejection_and_unresolved(self):
        row = self.rows["example"]["baseline"]
        for key in ("sequence", "atom_set", "format"):
            with patch.dict(self.base["checks"], {key: False}):
                with self.assertRaises(ValueError):
                    self.validate()
                with patch.dict(row, outcome="invalid"), patch.dict(self.base, outcome="invalid"):
                    self.assertEqual(self.validate()["records"], 2)
        row["unacknowledged"] = 1
        with self.assertRaises(ValueError):
            self.validate()
        self.base["outcome"] = row["outcome"] = "pending"
        self.assertEqual(self.validate()["records"], 2)

    def test_missing_needs_confirmation(self):
        self.rows["example"]["baseline"]["outcome"] = "missing"
        self.base.update(outcome="missing", submission_sha256=None)
        for field in ("examined_sha256", "checks"):
            del self.base[field]
        with self.assertRaises(ValueError):
            self.validate()
        self.base["absent_confirmed"] = True
        self.assertEqual(self.validate()["records"], 2)

    def test_workflow_proof(self):
        self.rows["example"]["workflow"] = self.rows["example"]["baseline"].copy()
        workflow = self.record("example", "workflow", 2)
        self.data["attempts"].append(workflow)
        self.assertEqual(self.validate()["records"], 3)
        for bad in (dict(instructions_sha256=None), dict(instructions_sha256=self.skills["instructions_sha256"]),
                    dict(arm="skills"), dict(session=self.base["session"])):
            with patch.dict(workflow, bad), self.assertRaises(ValueError):
                self.validate()

    def test_common_triplets(self):
        tasks = {"a": {"units": ["x"]}, "b": {"units": ["y", "z"]}, "c": {"units": ["w"]}}
        for pending in report.THREE:
            table = io.StringIO()
            writer = csv.DictWriter(table, fieldnames=report.FIELDS)
            writer.writeheader()
            for task in tasks:
                for arm, score in zip(report.THREE, (10, 20, 30)):
                    row = dict(model="m", revision="r", scoring="s", task=task, arm=arm, attempt=1,
                               outcome="valid", gdt_ts=score, tm_score=0.1, calls=1, unknown=0,
                               unacknowledged=0, output_tokens=3)
                    if (task, arm) == ("a", "baseline"):
                        row.update(outcome="missing", gdt_ts=0, tm_score=0)
                    if (task, arm) == ("a", "workflow"):
                        row.update(outcome="invalid", gdt_ts=4)
                    if (task, arm) == ("c", pending):
                        row.update(outcome="pending", gdt_ts="", tm_score="", unacknowledged=1)
                    writer.writerow(row)
            raw = table.getvalue().encode()
            identity, rows = report.parse(raw, tasks, report.THREE)
            result = report.summarize(identity, rows, tasks, report.THREE)
            self.assertEqual(result["pending"], ["c"])
            self.assertEqual(result["all_valid"]["n"], 1)
            self.assertEqual(result["workflow"]["valid"], 1)
            self.assertEqual(result["workflow"]["calls"], 2)
            self.assertEqual(result["unit_mean"]["gdt_ts"]["baseline"], 20 / 3)
            self.assertEqual({k: (v["n"], v["delta_gdt_ts"]) for k, v in result["common_contrasts"].items()},
                             {"workflow_minus_baseline": (2, 7), "skills_minus_workflow": (2, 18),
                              "skills_minus_baseline": (2, 25)})
            with self.assertRaises(ValueError):
                report.parse(raw, tasks)
            for bad in (raw.replace(b"pending,,,", b"valid,1,0.1,"), raw[:raw.rfind(b"\n", 0, -1)]):
                with self.assertRaises(ValueError):
                    report.parse(bad, tasks, report.THREE)

    def test_end_to_end_synthetic_unit_table(self):
        self.check_sheet(report.ARMS, True, 116, 82)
        self.check_sheet(report.THREE, True, 174, 123)
        self.check_sheet(report.THREE, False, 123, 123)

    def check_sheet(self, arms, by_unit, count, attempts):
        with TemporaryDirectory() as tmp:
            sheet, proof = Path(tmp) / "table.csv", Path(tmp) / "proof.json"
            report.template(sheet, *self.identity, self.tasks, by_unit=by_unit, arms=arms)
            with sheet.open(encoding="utf8") as f:
                rows = list(csv.DictReader(f))
            with sheet.open("w", newline="", encoding="utf8") as f:
                self.assertEqual(len(rows), count)
                writer = csv.DictWriter(f, fieldnames=report.FIELDS + (["unit"] if by_unit else []))
                writer.writeheader()
                for row in rows:
                    writer.writerow(dict(row, outcome="valid", gdt_ts=1, tm_score=0.01, calls=1,
                                         unknown=0, unacknowledged=0, output_tokens=5))
            self.data.update(csv_sha256=digest(sheet.read_bytes()),
                             attempts=[self.record(task, arm, len(arms)*i+j) for i, task in enumerate(self.tasks)
                                       for j, arm in enumerate(arms)])
            proof.write_text(json.dumps(self.data), encoding="utf8")
            argv = ["report.py", str(sheet), "--evidence", str(proof), "--config-sha256", self.pin, "--json"]
            if arms == report.THREE:
                argv.append("--three-arm")
            output = io.StringIO()
            with patch.object(sys, "argv", argv), contextlib.redirect_stdout(output):
                report.main()
            result = json.loads(output.getvalue())
            self.assertEqual(result["evidence"]["records"], attempts)
            self.assertEqual((result["paired"]["n"], result["paired_units"]), (41, 58))
            self.assertEqual(result["coverage"]["outside_roster_tasks"], 12)
            self.assertEqual(result["coverage"]["outside_roster_units"], 17)
