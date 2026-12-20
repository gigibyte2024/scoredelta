import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scoredelta import review as sd

ROOT = Path(__file__).resolve().parents[1]
HEAD = "case_id,y_true,baseline,candidate,cohort\n"


class Comparison(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)

    def run_case(self, rows, *args, invalid=False):
        csv = self.folder / "input.csv"
        csv.write_text(HEAD + rows, encoding="utf8")
        res = subprocess.run(
            [
                sys.executable,
                "-m",
                "scoredelta",
                "compare",
                str(csv),
                "--out",
                str(self.folder),
                "--group",
                "cohort",
                *args,
            ],
            capture_output=True,
        )
        if invalid:
            self.assertEqual(res.returncode, 2)
            self.assertFalse((self.folder / "summary.json").exists())
            return
        self.assertEqual(res.returncode, 0, res.stderr)
        self.html = (self.folder / "report.html").read_text(encoding="utf8")
        return json.loads((self.folder / "summary.json").read_text())

    def test_examples(self):
        for name, expected in [
            ("threshold", [("New_Visitor", "recall")]),
            ("original", [(None, "recall"), ("Returning_Visitor", "recall")]),
        ]:
            result = self.run_case(
                (ROOT / "examples" / f"{name}.csv").read_text().split("\n", 1)[1]
            )
            self.assertEqual(
                [
                    (g["value"], c["metric"])
                    for g in result["groups"]
                    for c in g["checks"]
                    if c["status"] == "review"
                ],
                expected,
            )
            self.assertEqual(result["skipped"], 2)
            if name == "threshold":
                self.assertIn("Missed positives went from 46 to 56", self.html)
                g = next(g for g in result["groups"] if g["value"] == "New_Visitor")
                self.assertAlmostEqual(g["checks"][1]["adjusted_p"], 0.01171875)
                self.assertEqual(g["fn_change"], 10)

    def test_accuracy_only(self):
        r = self.run_case("".join(f"{i},0,0,1,A\n" for i in range(100)))
        a, b = r["groups"][0]["checks"]
        self.assertEqual(a["status"], "review")
        self.assertEqual(b["status"], "undefined")
        self.assertIsNone(b["delta_pp"])

    def test_rare_positives(self):
        r = self.run_case("".join(f"{i},{int(i<29)},1,0,A\n" for i in range(200)))
        self.assertEqual(r["groups"][0]["checks"][1]["status"], "insufficient")
        self.assertEqual(r["eligible_tests"], 2)

    def test_recall_cutoff_inclusive(self):
        rows = "".join(f"{i},1,1,{int(i>=10)},A\n" for i in range(200))
        r = self.run_case(rows, "--accuracy-drop", "6")
        self.assertEqual(r["flags"], 2)
        self.assertEqual(
            self.run_case(rows, "--recall-drop", "6", "--accuracy-drop", "6")["flags"],
            0,
        )

    def test_no_eligible_and_html(self):
        r = self.run_case("privateid,1,1,0,<script>\n2,0,1,0,\n")
        self.assertEqual(r["decision"], "insufficient_evidence")
        self.assertIn("&lt;script&gt;", self.html)
        self.assertIn("(missing)", self.html)
        self.assertNotIn("privateid", self.html + json.dumps(r))

    def test_inconclusive_and_no_flip(self):
        r = self.run_case(
            "1,1,1,0,A\n2,0,0,1,A\n3,1,1,1,B\n",
            "--min-positives",
            "1",
            "--min-cases",
            "1",
        )
        self.assertEqual(r["groups"][0]["checks"][1]["status"], "inconclusive")
        self.assertEqual(r["groups"][2]["checks"][1]["p"], 1)

    def test_validation(self):
        for rows in [
            "",
            "1,1,0,A",
            "1,1,0,0,A\n1,1,0,0,B",
            ",0,0,0,A",
            "x,1,,1,A",
            "x,2,0,1,A",
        ]:
            self.run_case(rows, invalid=True)
        self.run_case("x,1,1,1,A", "--alpha", "nan", invalid=True)
        self.run_case("x,1,1,1,A", "--group", "cohort", invalid=True)

    def test_exact_and_holm(self):
        self.assertAlmostEqual(sd.exact_p(3, 10), 0.09228515625)
        self.assertAlmostEqual(sd.exact_p(10, 3), sd.exact_p(3, 10))
        checks = [{"p": v} for v in [0.016, 0.01, 0.011, None]]
        self.assertEqual(sd.holm(checks), 3)
        self.assertEqual([c["adjusted_p"] for c in checks[:3]], [0.03] * 3)
