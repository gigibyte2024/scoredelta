"""Shared entry point for the terminal and browser reports."""

import hashlib
from dataclasses import asdict

from .data import read_cases
from .review import compare


def analyze(
    path,
    *,
    version,
    policy,
    groups=(),
    columns=(),
    baseline_id="baseline",
    candidate_id="candidate",
    baseline_cutoff=None,
    candidate_cutoff=None,
    excluded=0,
):
    if excluded < 0:
        raise ValueError("Excluded cases cannot be negative.")
    if not baseline_id.strip() or not candidate_id.strip():
        raise ValueError("Both models need a name.")
    if len(set(groups)) != len(groups):
        raise ValueError("Choose distinct group columns.")
    if columns:
        from .discovery import discover

        report = discover(path, list(columns), list(groups), policy)
    else:
        report = compare(read_cases(path, list(groups)), policy)

    report["version"] = version
    report["settings"] = {
        **asdict(policy),
        "baseline_id": baseline_id,
        "candidate_id": candidate_id,
        "baseline_cutoff": baseline_cutoff,
        "candidate_cutoff": candidate_cutoff,
        "excluded": excluded,
        "group": list(groups),
    }
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
    report["input_sha256"] = digest.hexdigest()
    warnings = []
    if excluded:
        warnings.append(f"{excluded} cases were excluded before export.")
    if report["skipped"]:
        warnings.append(
            f"{report['skipped']} checks lacked enough observations. See the group results."
        )
    if report["inconclusive"]:
        warnings.append(
            "Some drops met the practical threshold but lacked statistical support."
        )
    if any(g["column"] is not None and g["value"] is None for g in report["groups"]):
        warnings.append("Blank category values are counted as a separate group.")
    if any(
        not rule["heldout_cases"]
        for rule in report.get("discovery", {}).get("rules", [])
    ):
        warnings.append(
            "Some learned groups have no matching cases in the evaluation split."
        )
    report["warnings"] = warnings
    return report
