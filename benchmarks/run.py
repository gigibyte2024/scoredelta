"""Compare four review strategies on matched synthetic test cases."""

import argparse
import csv
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from random import Random

from scoredelta.data import Case, aggregate
from scoredelta.discovery import evaluate, split
from scoredelta.review import Policy, compare

COLUMNS = ["visitor", "device", "day"]
TARGET = {"visitor": ["new"], "device": ["mobile"]}


def simulate(seed, inject, n=9000):
    rng = Random(seed)
    for i in range(n):
        visitor = rng.choice(["new", "repeat", "member"])
        device = rng.choice(["desktop", "tablet", "mobile"])
        day = rng.choice(["weekday", "weekend"])
        truth = int(rng.random() < 0.35)
        affected = inject and truth and visitor == "new" and device == "mobile"
        # Shared 12% error rate plus matched 3% losses and gains.
        # In planted runs, another 12% of affected positives become errors.
        u = rng.random()
        before = truth ^ int(u < 0.15)
        after = truth ^ int(u < 0.12 or 0.15 <= u < (0.30 if affected else 0.18))
        yield Case(
            f"{seed}-{i}",
            (truth, before, after),
            dict(zip(COLUMNS, (visitor, device, day))),
        )


def trial(seed, inject):
    policy = Policy()
    train, test = split(simulate(seed, inject))
    overall = aggregate(test, [])
    pairs = defaultdict(Counter, overall)
    for row in test:
        for a, b in combinations(COLUMNS, 2):
            pairs[(a, b), (row.features[a], row.features[b])][row.outcome] += 1
    pair_report = compare(pairs, policy)
    exact_pair = any(
        g["column"] == ("visitor", "device")
        and g["value"] == ("new", "mobile")
        and any(c["status"] == "review" for c in g["checks"])
        for g in pair_report["groups"]
    )
    result = evaluate(train, test, COLUMNS, [], policy)
    target_rules = {
        r["name"] for r in result["discovery"]["rules"] if r["conditions"] == TARGET
    }
    exact = any(
        g.get("rule") in target_rules
        and any(c["status"] == "review" for c in g["checks"])
        for g in result["groups"]
    )
    return {
        "overall": bool(compare(overall, policy)["flags"]),
        "named": bool(compare(aggregate(test, COLUMNS), policy)["flags"]),
        "all_pairs": bool(pair_report["flags"]),
        "exact_pair": exact_pair,
        "discovery": bool(result["flags"]),
        "exact_group": exact,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--save-example", type=Path)
    parser.add_argument(
        "--seed", type=int, default=0, help="Seed for the saved example only"
    )
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("Choose at least one run.")
    if args.save_example:
        args.save_example.parent.mkdir(parents=True, exist_ok=True)
        with args.save_example.open("x", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(["case_id", "y_true", "baseline", "candidate", *COLUMNS])
            for case in simulate(args.seed, True):
                writer.writerow([case.id, *case.outcome, *case.features.values()])
    for inject in (True, False):
        totals = Counter()
        for seed in range(args.runs):
            totals.update(trial(seed, inject))
        print("Planted" if inject else "Control", args.runs, dict(totals))


if __name__ == "__main__":
    main()
