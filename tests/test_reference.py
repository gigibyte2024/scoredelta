"""Acceptance cases from the ScoreDelta product brief."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scoredelta.analysis import analyze
from scoredelta.report import write_report
from scoredelta.review import Policy

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class ReferenceTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def run_report(self, source, **options):
        report = analyze(
            source, version="test", groups=["visitor_type"], policy=Policy(), **options
        )
        write_report(report, self.root, source)
        self.assertEqual(json.loads((self.root / "summary.json").read_text()), report)
        return report, (self.root / "report.html").read_text()

    def test_both_reference_reports(self):
        for name, correct, positive, missed in [
            ("original", (4291, 4432), (598, 425), (43, 46)),
            ("threshold", (4432, 4425), (425, 415), (46, 56)),
        ]:
            result, html = self.run_report(EXAMPLES / (name + ".csv"))
            groups = {g["value"]: g for g in result["groups"]}
            self.assertEqual(groups[None]["cases"], 4932)
            self.assertEqual(groups[None]["positives"], 763)
            self.assertEqual(groups["Other"]["positives"], 8)
            self.assertEqual(result["eligible_tests"], 6)
            for i, key in enumerate(("baseline", "candidate")):
                counts = groups[None][key]
                self.assertEqual(counts["tp"] + counts["tn"], correct[i])
                self.assertEqual(counts["tp"], positive[i])
                self.assertEqual(groups["New_Visitor"][key]["fn"], missed[i])
            self.assertIn("Too few cases (min 30)", html)
            self.assertIn(result["input_sha256"], html)

    def test_reordering_and_metadata(self):
        path = self.root / "cases.csv"
        rows = [f"private-{i},{int(i<12)},0,0," for i in range(200)]
        results = []
        for seq in (rows, rows[::-1]):
            path.write_text(
                "case_id,y_true,baseline,candidate,visitor_type\n" + "\n".join(seq)
            )
            result, html = self.run_report(path, excluded=9, candidate_cutoff="<0.6>")
            self.assertEqual(result["flags"], 0)
            self.assertEqual(result["skipped"], 2)
            self.assertIn("9 cases were excluded", html)
            self.assertIn("&lt;0.6&gt;", html)
            self.assertNotIn("private-", html + json.dumps(result))
            results.append(result)
        self.assertNotEqual(
            results[0].pop("input_sha256"), results[1].pop("input_sha256")
        )
        self.assertEqual(*results)

    def test_invalid_columns(self):
        for header in [
            "case_id,y_true,baseline,baseline,visitor_type",
            "id,label,prediction",
        ]:
            path = self.root / "cases.csv"
            path.write_text(header + "\n")
            with self.assertRaises(ValueError):
                self.run_report(path)
        self.assertFalse((self.root / "report.html").exists())

    def test_discovery_demo(self):
        result = analyze(
            EXAMPLES / "interaction.csv",
            version="test",
            policy=Policy(),
            columns=["visitor", "device", "day"],
        )
        self.assertEqual(result["discovery"]["heldout_cases"], 4500)
        confirmed = [
            g
            for g in result["groups"]
            if any(c["status"] == "review" for c in g["checks"])
        ]
        self.assertEqual(len(confirmed), 1)
        self.assertEqual(confirmed[0]["fn_change"], 23)
        self.assertEqual(confirmed[0]["positives"], 178)
