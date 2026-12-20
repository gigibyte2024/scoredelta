"""Command line entry point for ScoreDelta."""

import argparse
import csv
from importlib.metadata import version
from pathlib import Path

from .analysis import analyze
from .report import write_report
from .review import Policy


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
    parser.add_argument("--baseline-cutoff", help="Description only, e.g. 0.50")
    parser.add_argument(
        "--candidate-cutoff", help="Description only, e.g. 0.60 for new visitors"
    )
    parser.add_argument(
        "--excluded",
        type=int,
        default=0,
        help="Unresolved cases excluded before export",
    )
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
        report = analyze(
            args.csv,
            version=version("scoredelta"),
            policy=policy,
            groups=args.group,
            columns=args.discover,
            baseline_id=args.baseline_id,
            candidate_id=args.candidate_id,
            baseline_cutoff=args.baseline_cutoff,
            candidate_cutoff=args.candidate_cutoff,
            excluded=args.excluded,
        )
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
