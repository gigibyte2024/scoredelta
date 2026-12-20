"""Paired comparisons for the full CSV and each requested group."""

from collections import Counter
from dataclasses import dataclass

from scipy.stats import binomtest


@dataclass(frozen=True)
class Policy:
    accuracy_drop: float = 3
    recall_drop: float = 5
    min_cases: int = 100
    min_positives: int = 30
    alpha: float = 0.05

    def __post_init__(self):
        if not 0 < self.alpha < 1:
            raise ValueError("alpha must be between 0 and 1.")
        if not (0 < self.accuracy_drop <= 100 and 0 < self.recall_drop <= 100):
            raise ValueError(
                "Enter drops in percentage points above 0 and at most 100."
            )
        if min(self.min_cases, self.min_positives) < 1:
            raise ValueError("Minimum sample sizes must be positive.")


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def metrics(tp, fp, tn, fn):
    return {
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "accuracy": (tp + tn) / (tp + fp + tn + fn),
        "recall": ratio(tp, tp + fn),
        "precision": ratio(tp, tp + fp),
        "false_negative_rate": ratio(fn, tp + fn),
        "false_positive_rate": ratio(fp, tn + fp),
    }


def exact_p(wins, losses):
    # Exact McNemar test on the pairs where correctness changed.
    if wins + losses == 0:
        return 1.0
    return binomtest(wins, wins + losses).pvalue


def check(metric, denominator, minimum, threshold, wins, losses, baseline, candidate):
    status = "eligible"
    if not denominator:
        status = "undefined"
    elif denominator < minimum:
        status = "insufficient"
    return {
        "metric": metric,
        "denominator": denominator,
        "minimum": minimum,
        "baseline": baseline[metric],
        "candidate": candidate[metric],
        "delta_pp": ratio(100 * (wins - losses), denominator),
        "threshold_pp": threshold,
        "wins": wins,
        "losses": losses,
        "p": exact_p(wins, losses) if status == "eligible" else None,
        "adjusted_p": None,
        "status": status,
    }


def summarize(key, counts, policy):
    # Each counter key is (truth, old prediction, new prediction).
    old = Counter()
    new = Counter()
    for (truth, before, after), count in counts.items():
        old[truth, before] += count
        new[truth, after] += count

    def scores(pairs):
        return metrics(tp=pairs[1, 1], fp=pairs[0, 1], tn=pairs[0, 0], fn=pairs[1, 0])

    baseline, candidate = scores(old), scores(new)
    n = sum(counts.values())
    positives = baseline["tp"] + baseline["fn"]
    recovered = counts[1, 0, 1]
    missed = counts[1, 1, 0]
    accuracy = check(
        "accuracy",
        n,
        policy.min_cases,
        policy.accuracy_drop,
        recovered + counts[0, 1, 0],
        missed + counts[0, 0, 1],
        baseline,
        candidate,
    )
    recall = check(
        "recall",
        positives,
        policy.min_positives,
        policy.recall_drop,
        recovered,
        missed,
        baseline,
        candidate,
    )
    return {
        "column": key[0],
        "value": key[1],
        "cases": n,
        "positives": positives,
        "baseline": baseline,
        "candidate": candidate,
        "fn_change": candidate["fn"] - baseline["fn"],
        "checks": [accuracy, recall],
    }


def holm(checks):
    """Adjust all eligible tests together, including improvements."""
    eligible = [c for c in checks if c["p"] is not None]
    eligible.sort(key=lambda c: c["p"])
    previous = 0.0
    for index, check in enumerate(eligible):
        adjusted = (len(eligible) - index) * check["p"]
        previous = max(previous, min(1.0, adjusted))
        check["adjusted_p"] = previous
    return len(eligible)


def compare(counts, policy):
    groups = [summarize(key, rows, policy) for key, rows in counts.items()]
    checks = [check for group in groups for check in group["checks"]]
    eligible = holm(checks)
    for c in checks:
        if c["status"] != "eligible":
            continue
        if c["delta_pp"] > -c["threshold_pp"]:
            c["status"] = "within_limit"
        elif c["adjusted_p"] < policy.alpha:
            c["status"] = "review"
        else:
            c["status"] = "inconclusive"

    flags = sum(c["status"] == "review" for c in checks)
    decision = "review" if flags else "no_configured_flag"
    if not eligible:
        decision = "insufficient_evidence"
    return {
        "decision": decision,
        "flags": flags,
        "skipped": len(checks) - eligible,
        "inconclusive": sum(c["status"] == "inconclusive" for c in checks),
        "eligible_tests": eligible,
        "groups": groups,
    }
