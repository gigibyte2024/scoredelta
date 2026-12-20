import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scoredelta.data import Case
from scoredelta.discovery import evaluate, learn, split
from scoredelta.review import Policy


def fixture():
    for i in range(2000):
        new = i % 2 == 0
        mobile = i % 4 < 2
        target = new and mobile
        truth = int(i % 8 < 4)
        yield Case(
            str(i),
            (truth, truth, 0 if target else truth),
            {
                "visitor": "new" if new else "returning",
                "device": "mobile" if mobile else "desktop",
            },
        )


class DiscoveryTests(unittest.TestCase):
    columns = ["visitor", "device"]

    def setUp(self):
        self.training, self.test = split(fixture())
        self.policy = Policy()

    def evaluate(self):
        return evaluate(self.training, self.test, self.columns, [], self.policy)

    def test_recovers_intersection(self):
        report = self.evaluate()
        details = report["discovery"]
        self.assertEqual(details["training_cases"], 1000)
        self.assertEqual(report["groups"][0]["cases"], 1000)
        self.assertEqual(
            details["rules"][0]["conditions"],
            {"visitor": ["new"], "device": ["mobile"]},
        )
        self.assertEqual(len(details["rules"]), 1)
        self.assertEqual(report["groups"][1]["checks"][1]["status"], "review")

    def test_split_ignores_row_order(self):
        self.assertEqual(split(reversed(list(fixture()))), (self.training, self.test))
        self.assertFalse({r.id for r in self.training} & {r.id for r in self.test})

    def test_changing_heldout_outcomes_cannot_change_rules(self):
        before = self.evaluate()
        for case in self.test:
            y, old, _ = case.outcome
            case.outcome = (y, old, old)
        after = self.evaluate()
        self.assertEqual(before["discovery"], after["discovery"])
        self.assertEqual(after["flags"], 0)

    def test_no_discovery_for_equal_predictions(self):
        for case in self.training:
            case.outcome = (1, 1, 1)
        self.assertEqual(self.evaluate()["discovery"]["rules"], [])

    def test_unknown_values_do_not_match(self):
        for case in self.test:
            case.features["device"] = "other"
        report = self.evaluate()
        self.assertEqual(report["discovery"]["rules"][0]["heldout_cases"], 0)
        self.assertEqual(len(report["groups"]), 1)

    def test_no_duplicate_named_groups(self):
        self.assertEqual(
            learn(self.training, ["visitor"], ["visitor"], self.policy), []
        )

    def test_reject_high_cardinality(self):
        for case in self.training:
            case.features["visitor"] = case.id
        with self.assertRaisesRegex(ValueError, "32"):
            self.evaluate()

    def test_cli_with_named_and_learned_groups(self):
        with tempfile.TemporaryDirectory() as folder:
            csv = Path(folder) / "input.csv"
            with csv.open("w") as f:
                f.write("case_id,y_true,baseline,candidate,visitor,device\n")
                for case in fixture():
                    f.write(
                        ",".join(
                            [
                                case.id,
                                *map(str, case.outcome),
                                case.features["visitor"],
                                case.features["device"],
                            ]
                        )
                        + "\n"
                    )
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "scoredelta",
                    "compare",
                    str(csv),
                    "--discover",
                    "visitor",
                    "--discover",
                    "device",
                    "--group",
                    "visitor",
                    "--out",
                    folder,
                ],
                check=True,
                capture_output=True,
            )
            result = json.loads((Path(folder) / "summary.json").read_text())
            html = (Path(folder) / "report.html").read_text()
            self.assertIn("Subgroup discovery", html)
            self.assertIn("Rule 1", html)
            self.assertEqual(result["eligible_tests"], 8)
            self.assertEqual(
                sum(g["cases"] for g in result["groups"] if g["column"] == "visitor"),
                1000,
            )
