import csv
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import report
import verify


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.tasks = {"one": {"units": ["a"]}, "two": {"units": ["b", "c"]}}
        self.rows = [
            ["demo", "r1", "test", task, arm, "1", "valid", "10", "0.1", "2", "0", "1", "30"]
            for task in self.tasks for arm in report.ARMS
        ]

    def evaluate(self):
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(report.FIELDS)
        writer.writerows(self.rows)
        return report.summarize(*report.parse(buf.getvalue().encode(), self.tasks), self.tasks)

    def test_weight_by_task_and_retain_invalid_and_missing(self):
        self.rows[0][6:9] = ["missing", "0", "0"]
        self.rows[2][6:9] = ["invalid", "4", "0.1"]
        result = self.evaluate()
        self.assertEqual(result["baseline"]["gdt_ts"], 2)
        self.assertEqual(result["paired"]["delta_gdt_ts"], 8)
        self.assertEqual(result["both_valid"]["n"], 0)

    def test_pending_removes_both_sides_not_delivery_gaps(self):
        self.rows[0][6:9] = ["pending", "", ""]
        self.rows[0][10] = "1"
        result = self.evaluate()
        self.assertEqual(result["pending"], ["one"])
        self.assertEqual(result["skills"]["calls"], 2)
        self.assertEqual(result["paired_units"], 2)
        self.rows[2][6:9] = ["pending", "", ""]
        self.assertIsNone(self.evaluate()["paired"]["delta_gdt_ts"])
        self.assertEqual(self.evaluate()["submission_transitions"], {})

    def test_joint_win_requires_both_strict_changes_on_the_same_task(self):
        self.rows[1][7] = "11"
        self.rows[3][-1] = "29"
        result = self.evaluate()["paired"]
        self.assertEqual((result["wins"], result["fewer_output_tokens"]), (1, 1))
        self.assertEqual(result["wins_with_fewer_output_tokens"], 0)
        self.rows[1][-1] = "29"
        self.assertEqual(self.evaluate()["paired"]["wins_with_fewer_output_tokens"], 1)

    def test_reject_bad_scores_and_identity_drift(self):
        original = self.rows[0][:]
        for key, value in [("model", "other"), ("revision", "r2"), ("scoring", "new"),
                           ("task", "extra"), ("attempt", "2"), ("outcome", "missing"),
                           ("outcome", "pending"), ("gdt_ts", "nan"), ("tm_score", "1.2"),
                           ("calls", "-1"), ("unknown", "1"), ("unacknowledged", "3")]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                self.rows[0] = original[:]
                self.rows[0][report.FIELDS.index(key)] = value
                self.evaluate()

    def test_reject_duplicates_or_missing_rows(self):
        self.rows.append(self.rows[1])
        with self.assertRaises(ValueError):
            self.evaluate()
        self.rows = self.rows[:3]
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_template_no_results_or_overwrite(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "scores.csv"
            report.template(path, "example", "r2", "new", self.tasks)
            with path.open(encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 4)
            self.assertTrue(all(r["model"] == "example" and not r["outcome"] for r in rows))
            with self.assertRaises(FileExistsError):
                report.template(path, "example", "r2", "new", self.tasks)

    def test_snapshot(self):
        config, tasks = verify.snapshot()
        verify.verify_skills(config)
        raw = verify.check((verify.ROOT / "results.csv").read_bytes(), config["results_sha256"], "csv")
        result = report.summarize(*report.parse(raw, tasks), tasks)
        self.assertEqual(len(tasks), 41)
        self.assertEqual((result["paired"]["n"], result["paired_units"]), (34, 50))
        self.assertEqual([result["paired"][k] for k in ("wins", "losses", "ties")], [24, 9, 1])
        self.assertAlmostEqual(result["paired"]["delta_gdt_ts"], 3.5866911764705884)
        self.assertAlmostEqual(result["both_valid"]["delta_gdt_ts"], 2.6823611111111116)
        for arm, expected in [("baseline", (23, 5041, 15988941, 147, 0.1242)),
                              ("skills", (25, 1736, 5657426, 45, 0.1484))]:
            r = result[arm]
            self.assertEqual((r["valid"], r["calls"], r["output_tokens"], r["unacknowledged"],
                              round(r["tm_score"], 4)), expected)

    def test_wrong_input_cannot_write(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "cases.json"
            with self.assertRaises(ValueError):
                verify.restore(verify.ROOT / "tasks.json", path)
            self.assertFalse(path.exists())

    @unittest.skipUnless(os.getenv("DFB_SET_JSON"), "optional pinned input file")
    def test_restoration_and_collision(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "cases.json"
            source = Path(os.environ["DFB_SET_JSON"])
            verify.restore(source, path)
            verify.restore(source, path)
            self.assertEqual(list(json.loads(path.read_bytes())), list(verify.snapshot()[1]))
            path.write_bytes(b"existing")
            with self.assertRaises(ValueError):
                verify.restore(source, path)
            self.assertEqual(path.read_bytes(), b"existing")


if __name__ == "__main__":
    unittest.main()
