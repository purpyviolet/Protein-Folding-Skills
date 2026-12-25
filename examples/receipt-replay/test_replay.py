import unittest
from xml.etree import ElementTree

import replay
import report
import verify


class ReplayTests(unittest.TestCase):
    def test_bad_candidate_never_replaces_checkpoint(self):
        event, = replay.replay(replay.SCENARIOS["rejected"])
        self.assertEqual((event["returncode"], event["action"]), (1, "keep"))
        self.assertNotEqual(event["before"], event["candidate"])
        self.assertEqual(event["after"], verify.digest(replay.INITIAL))

    def test_repair_replaces_only_after_success(self):
        first, second = replay.replay(replay.SCENARIOS["recovered"])
        self.assertEqual(first["before"], first["after"])
        self.assertEqual(first["after"], second["before"])
        self.assertEqual((second["returncode"], second["action"]), (0, "replace"))
        self.assertEqual(second["after"], verify.digest(replay.FIXED))

    def test_unknown_stops_even_after_exit_zero(self):
        event, = replay.replay(replay.SCENARIOS["pending"] + replay.SCENARIOS["recovered"])
        self.assertEqual((event["returncode"], event["action"]), (0, "pending"))
        self.assertEqual(event["after"], event["before"])


class PreviewTests(unittest.TestCase):
    def test_chart_counts_match_regraded_pairs(self):
        transitions = report.published(*verify.snapshot(), official=True)["submission_transitions"]
        chart = ElementTree.parse(verify.ROOT.parent / "assets" / "submission-outcomes.svg")
        cells = chart.findall(".//*[@data-transition]")
        self.assertEqual(len(cells), 9)
        for cell in cells:
            self.assertEqual(int(cell.text), transitions.get(cell.attrib["data-transition"], 0))
