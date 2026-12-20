"""Rebuild the two example CSVs from the UCI shopping sessions archive."""

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier


def main():
    sessions = pd.read_csv("shop.zip")
    train, test = train_test_split(
        sessions, test_size=0.4, stratify=sessions.Revenue, random_state=42
    )
    features = sessions.columns[:10]
    tree = DecisionTreeClassifier(max_depth=1, random_state=42)
    forest = RandomForestClassifier(n_estimators=100, max_depth=8, random_state=42)
    for model in (tree, forest):
        model.fit(train[features], train.Revenue)

    scores = forest.predict_proba(test[features])[:, 1]
    visitors = test.VisitorType.to_numpy()
    cutoff = np.where(visitors == "New_Visitor", 0.60, 0.50)
    comparisons = {
        "original": (tree.predict(test[features]), scores > 0.50),
        "threshold": (scores > 0.50, scores > cutoff),
    }
    for name, (baseline, candidate) in comparisons.items():
        rows = pd.DataFrame(
            {
                "case_id": np.arange(1, len(test) + 1),
                "y_true": test.Revenue.to_numpy().astype(int),
                "baseline": baseline.astype(int),
                "candidate": candidate.astype(int),
                "visitor_type": visitors,
            }
        )
        rows.to_csv(Path(__file__).with_name(f"{name}.csv"), index=False)


if __name__ == "__main__":
    main()
