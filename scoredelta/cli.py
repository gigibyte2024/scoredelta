"""Command line entry point for ScoreDelta."""

import argparse
import csv
import hashlib
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path

from .data import read_cases
from .report import write_report
from .review import Policy, compare


def main():
    parser = argparse.ArgumentParser(
        prog="scoredelta", description="Compare paired binary predictions."
    )
    parser.add_argument("command", choices=["compare"])
    parser.add_argument("csv", type=Path)
    parser.add_argument(
        "--group",
        action="append",
        default=[],
        help="Repeat for separate categorical breakdowns",
    )
    parser.add_argument(
        "--discover",
        action="append",
        default=[],
        metavar="COLUMN",
        help="Learn groups on half the CSV. Repeat for each categorical field.",
    )
    parser.add_argument(
        "--version", action="version", version="ScoreDelta " + version("scoredelta")
    )
    parser.add_argument("--out", type=Path, default=Path("review"))
    parser.add_argument("--baseline-id", default="baseline")
    parser.add_argument("--candidate-id", default="candidate")
    parser.add_argument(
        "--accuracy-drop",
        type=float,
        default=Policy.accuracy_drop,
        help="Drop in percentage points (default 3)",
    )
    parser.add_argument(
        "--recall-drop",
        type=float,
        default=Policy.recall_drop,
        help="Drop in percentage points (default 5)",
    )
    parser.add_argument("--min-cases", type=int, default=Policy.min_cases)
    parser.add_argument("--min-positives", type=int, default=Policy.min_positives)
    parser.add_argument("--alpha", type=float, default=Policy.alpha)
    args = parser.parse_args()
    try:
        policy = Policy(
            args.accuracy_drop,
            args.recall_drop,
            args.min_cases,
            args.min_positives,
            args.alpha,
        )
        if args.discover:
            from .discovery import discover

            report = discover(args.csv, args.discover, args.group, policy)
        else:
            report = compare(read_cases(args.csv, args.group), policy)
        report["version"] = version("scoredelta")
        report["settings"] = {
            **asdict(policy),
            "baseline_id": args.baseline_id,
            "candidate_id": args.candidate_id,
            "group": args.group,
        }
        digest = hashlib.sha256()
        with args.csv.open("rb") as source:
            for block in iter(lambda: source.read(65536), b""):
                digest.update(block)
        report["input_sha256"] = digest.hexdigest()
        write_report(report, args.out, args.csv)
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    if args.discover:
        info = report["discovery"]
        print(
            f"Discovery used {info['training_cases']} cases. "
            f"Checked {len(info['rules'])} learned rules on {info['heldout_cases']} held-out cases."
        )
    print(
        f"{report['decision']} | flags={report['flags']} skipped={report['skipped']} | {args.out}/report.html"
    )
