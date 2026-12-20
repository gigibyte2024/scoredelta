"""Find candidate slices on one split and evaluate frozen rules on the other."""

from collections import Counter
from dataclasses import dataclass
from hashlib import sha256

import numpy as np
from sklearn.tree import DecisionTreeRegressor

from .data import aggregate, cases
from .review import compare

MAX_RULES = 3


def split(rows):
    # Order by ID digest so changing file order or outcomes cannot change the split.
    ordered = sorted(rows, key=lambda row: sha256(row.id.encode()).digest())
    if len(ordered) < 2:
        raise ValueError("Discovery needs at least two independent cases.")
    mid = len(ordered) // 2
    return ordered[:mid], ordered[mid:]


@dataclass
class Rule:
    conditions: dict
    metric: str
    score: float

    def matches(self, row):
        return all(
            row.features[name] in values for name, values in self.conditions.items()
        )

    def label(self):
        parts = []
        for name, values in self.conditions.items():
            options = " or ".join("(missing)" if v is None else repr(v) for v in values)
            parts.append(
                f"{name} = {options}" if len(values) == 1 else f"{name} in ({options})"
            )
        return " and ".join(parts)


def candidate_rules(rows, columns, policy):
    # One indicator per observed category. No category order is assumed.
    levels = {}
    for name in columns:
        values = {row.features[name] for row in rows}
        if len(values) > 32:
            raise ValueError(
                f"{name} has over 32 discovery levels. Use broader categories."
            )
        levels[name] = sorted(values, key=lambda v: (v is None, v))
    indicators = [(name, v) for name in columns for v in levels[name]]
    matrix = np.array(
        [[row.features[k] == v for k, v in indicators] for row in rows], dtype=np.uint8
    )
    truth, before, after = np.array([row.outcome for row in rows]).T
    # +1 is a new error, -1 a correction, 0 unchanged.
    change = (before == truth).astype(int) - (after == truth).astype(int)
    for metric, mask, minimum in [
        ("accuracy", np.ones(len(rows), dtype=bool), policy.min_cases),
        ("recall", truth == 1, policy.min_positives),
    ]:
        if mask.sum() < 2 * minimum:
            continue
        model = DecisionTreeRegressor(
            max_depth=2, min_samples_leaf=minimum, random_state=42
        )
        model.fit(matrix[mask], change[mask])
        tree = model.tree_

        # Decode a leaf into allowed values. Unseen categories never match a rule.
        def walk(node, conditions):
            if tree.children_left[node] == -1:
                loss = float(tree.value[node, 0, 0])
                if conditions and loss > 0:
                    yield Rule(
                        conditions,
                        metric,
                        loss * float(tree.n_node_samples[node]) ** 0.5,
                    )
                return
            name, category = indicators[tree.feature[node]]
            others = [v for v in conditions.get(name, levels[name]) if v != category]
            yield from walk(tree.children_left[node], {**conditions, name: others})
            yield from walk(tree.children_right[node], {**conditions, name: [category]})

        yield from walk(0, {})


def learn(rows, columns, groups, policy):
    ranked = sorted(
        candidate_rules(rows, columns, policy), key=lambda rule: -rule.score
    )
    selected = []
    for rule in ranked:
        # Don't charge the same named category twice in the Holm family.
        if len(rule.conditions) == 1:
            name, values = next(iter(rule.conditions.items()))
            if name in groups and len(values) == 1:
                continue
        if any(rule.conditions == other.conditions for other in selected):
            continue
        selected.append(rule)
        if len(selected) == MAX_RULES:
            break
    return selected


def discover(path, columns, groups, policy):
    if len(columns) > 10 or len(set(columns)) != len(columns):
        raise ValueError("Choose up to 10 distinct discovery columns.")
    if len(set(groups)) != len(groups):
        raise ValueError("Choose distinct group columns.")
    training, heldout = split(cases(path, list(dict.fromkeys(groups + columns))))
    return evaluate(training, heldout, columns, groups, policy)


def evaluate(training, heldout, columns, groups, policy):
    rules = learn(training, columns, groups, policy)
    counts = aggregate(heldout, groups)
    details = []
    for index, rule in enumerate(rules, 1):
        key = (index, rule.label())
        hits = Counter(row.outcome for row in heldout if rule.matches(row))
        details.append(
            dict(
                name=f"Rule {index}",
                label=rule.label(),
                conditions=rule.conditions,
                learned_on=rule.metric,
                heldout_cases=sum(hits.values()),
            )
        )
        if hits:
            counts[key] = hits

    report = compare(counts, policy)
    for group in report["groups"]:
        if isinstance(group["column"], int):
            group["rule"] = f"Rule {group['column']}"
            group["column"] = None
    report["discovery"] = dict(
        columns=columns,
        training_cases=len(training),
        heldout_cases=len(heldout),
        rules=details,
    )
    return report
