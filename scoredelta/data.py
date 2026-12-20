"""Read paired decisions, keeping identifiers out of the report."""

import csv
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

REQUIRED = ("case_id", "y_true", "baseline", "candidate")


@dataclass
class Case:
    id: str
    outcome: tuple[int, int, int]
    features: dict[str, str | None]


def cases(path: Path, groups: list[str]) -> Iterator[Case]:
    if len(set(groups)) != len(groups) or set(groups).intersection(REQUIRED):
        raise ValueError(
            "Choose distinct group columns separate from the required fields."
        )

    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, [])
        if (
            not header
            or any(not name.strip() for name in header)
            or len(set(header)) != len(header)
        ):
            raise ValueError("Provide a header with unique, nonempty column names.")
        missing = set(REQUIRED).union(groups) - set(header)
        if missing:
            raise ValueError("Missing columns: " + ", ".join(sorted(missing)))

        for values in reader:
            if not values:
                continue
            location = f"CSV line {reader.line_num}: "
            if len(values) != len(header):
                raise ValueError(location + "wrong number of fields.")
            row = dict(zip(header, (value.strip() for value in values)))
            case_id = row["case_id"]
            if not case_id or case_id in seen:
                raise ValueError(location + "case_id must be nonempty and unique.")
            seen.add(case_id)

            decisions = tuple(row[name] for name in REQUIRED[1:])
            if not all(value in ("0", "1") for value in decisions):
                raise ValueError(
                    location + "y_true, baseline and candidate must each be 0 or 1."
                )
            outcome = tuple(map(int, decisions))
            yield Case(case_id, outcome, {name: row[name] or None for name in groups})

    if not seen:
        raise ValueError("No data rows found.")


def aggregate(rows, groups):
    counts = {(None, None): Counter()}
    for row in rows:
        counts[None, None][row.outcome] += 1
        for name in groups:
            key = (name, row.features[name])
            if key not in counts:
                counts[key] = Counter()
            counts[key][row.outcome] += 1
    return counts


def read_cases(path: Path, groups: list[str]) -> dict:
    return aggregate(cases(path, groups), groups)
