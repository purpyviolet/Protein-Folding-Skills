import csv
import io
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import regrade
import report
import units
import verify


class UnitSheetTests(unittest.TestCase):
    def setUp(self):
        self.tasks = {"one": {"units": ["a"]}, "two": {"units": ["b", "c"]}}
        self.rows = [
            dict(model="test", revision="1", scoring="mock", task=task, arm=arm,
                 attempt=1, outcome="valid", unit=unit, gdt_ts=score, tm_score=score / 100,
                 calls=5, unknown=0, unacknowledged=1, output_tokens=100)
            for task, spec in self.tasks.items() for arm in report.ARMS for unit in spec["units"]
            for score in [{"a": 10, "b": 20, "c": 40}[unit] if arm == "baseline" else 25]
        ]

    def evaluate(self, rows):
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=report.FIELDS + ["unit"])
        writer.writeheader()
        writer.writerows(rows)
        return report.summarize(*report.parse(buf.getvalue().encode(), self.tasks), self.tasks)

    def test_unit_weight_and_usage(self):
        result = self.evaluate(self.rows[::-1])
        self.assertEqual(result["baseline"]["gdt_ts"], 20)
        self.assertEqual(result["baseline"]["calls"], 10)
        self.assertEqual(result["skills"]["output_tokens"], 200)
        self.assertAlmostEqual(result["unit_mean"]["gdt_ts"]["baseline"], 70 / 3)
        self.assertAlmostEqual(result["unit_mean"]["tm_score"]["delta"], 0.25 - 0.7 / 3)
        self.assertEqual(result["both_valid"]["n"], 2)

    def test_require_complete_consistent_units(self):
        for change in (dict(unit="other"), dict(unit="b"), dict(calls=6),
                       dict(outcome="invalid"), dict(unknown=1), dict(attempt=2)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.evaluate(self.rows[:-1] + [dict(self.rows[-1], **change)])
        with self.assertRaises(ValueError):
            self.evaluate(self.rows[:-1])

    def test_pending_and_missing(self):
        for row in self.rows[2:4]:
            row.update(outcome="pending", gdt_ts="", tm_score="", unknown=1)
        self.rows[1].update(outcome="missing", gdt_ts=0, tm_score=0)
        result = self.evaluate(self.rows)
        self.assertEqual(result["paired_units"], 1)
        self.assertEqual(result["pending"], ["two"])
        self.assertEqual(result["unit_mean"]["gdt_ts"]["delta"], -10)
        self.assertEqual(result["skills"]["calls"], 5)
        self.assertEqual(result["skills"]["all_outcomes"], {"valid": 1, "missing": 1})

    def test_complete_template(self):
        _, tasks = verify.snapshot()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "units.csv"
            report.template(path, "sample", "r1", "independent", tasks, by_unit=True)
            with path.open(encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 116)
            self.assertTrue(all(not row["outcome"] for row in rows))
            for row in rows:
                row.update(outcome="valid", gdt_ts=1, tm_score=0.01, calls=1,
                           unknown=0, unacknowledged=0, output_tokens=1)
            self.tasks = tasks
            result = self.evaluate(rows)
            self.assertEqual((result["paired"]["n"], result["paired_units"]), (41, 58))


class OfficialTests(unittest.TestCase):
    def test_pinned_regrade(self):
        result = report.published(*verify.snapshot(), official=True)
        self.assertEqual(result["verified_qwen_unit_grades"], 108)
        self.assertEqual((result["paired"]["n"], result["paired_units"], len(result["pending"])),
                         (34, 50, 7))
        self.assertAlmostEqual(result["paired"]["delta_gdt_ts"], 3.5866911764705884)
        self.assertEqual(result["paired"]["fewer_output_tokens"], 28)
        self.assertEqual(result["paired"]["wins_with_fewer_output_tokens"], 21)
        self.assertEqual(result["both_valid"]["wins_with_fewer_output_tokens"], 14)
        self.assertEqual(result["submission_transitions"], {
            "valid_to_valid": 18, "valid_to_invalid": 2, "valid_to_missing": 3,
            "missing_to_valid": 7, "invalid_to_missing": 3, "missing_to_missing": 1,
        })
        self.assertAlmostEqual(result["unit_mean"]["gdt_ts"]["delta"], 5.0988)
        self.assertAlmostEqual(result["unit_mean"]["tm_score"]["delta"], 0.040128)
        self.assertAlmostEqual(result["historical_codex"]["gdt_ts"]["unit_mean"], 14.1606)

    def test_reject_grade_drift(self):
        _, tasks = verify.snapshot()
        evidence = verify.official_snapshot()
        _, rows = report.parse((verify.ROOT / "results.csv").read_bytes(), tasks)
        task = next(iter(tasks))
        evidence["rows"][task]["skills"]["units"][tasks[task]["units"][0]][0] += 1
        with self.assertRaisesRegex(ValueError, "regrade differs"):
            units.reconcile(evidence, tasks, rows)

    def test_reject_unpinned_input_before_extraction(self):
        config, _ = verify.snapshot()
        evidence = verify.official_snapshot()
        wrong = verify.ROOT / "results.csv"
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            list(regrade.references(wrong, evidence))
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            list(regrade.submissions({"baseline": wrong}, config, evidence))

    @unittest.skipUnless(os.getenv("DFB_OFFICIAL_ARCHIVE"), "optional original reference archive")
    def test_restricted_members(self):
        evidence = verify.official_snapshot()
        refs = dict(regrade.references(Path(os.environ["DFB_OFFICIAL_ARCHIVE"]), evidence))
        self.assertEqual(len(refs), 58)
        self.assertEqual(refs.keys(), evidence["references"].keys())
