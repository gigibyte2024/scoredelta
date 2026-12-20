# How ScoreDelta evaluates a change

```mermaid
flowchart TD
    A[Terminal] --> C[Paired CSV]
    B[Browser worker] --> C
    C --> D{Valid IDs, labels and decisions?}
    D -->|No| E[Explain the input error]
    D -->|Yes| F{Discovery requested?}
    F -->|No| G[Use all cases and requested groups]
    F -->|Yes| H[Split by stable ID hash]
    H --> I[Learn at most three rules on first half]
    H --> J[Reserve second half for evaluation]
    I --> K[Apply frozen rules to reserved cases]
    J --> K
    G --> L[Compute paired counts]
    K --> L
    L --> M[Check sample sizes and run exact paired tests]
    M --> N[Apply Holm correction and practical drop limits]
    N --> O[Aggregate comparison]
    O --> P[Offline HTML]
    O --> Q[JSON]
    O --> R[Browser view]
```

## Data boundaries

The CLI reads the local CSV and writes only aggregate results. The site serves precomputed examples. For custom files it downloads a Python runtime and libraries from jsDelivr, then executes the same analysis module inside a browser worker. File contents are never posted to an API. Closing the dialog terminates the worker. The user-selected file stays available in the form for reruns until it is replaced or the page is reloaded.

Model names, thresholds and group labels are visible in the exports. Never select a personal identifier as a group. Use the installed CLI on a trusted machine for sensitive data. Review small groups before sharing reports.

## Reading a result

For accuracy the denominator is every labeled case in a group. For recall it is only actual positives. A win changes a wrong decision to a correct one. A loss is the reverse. The percentage-point change equals 100 times (wins minus losses) divided by the denominator. Recall and false negative rate are complements, so there is one paired test for that pair of metrics.

A flag needs a practical drop and an adjusted p-value below the chosen level. A large drop with weak evidence is inconclusive. Insufficient groups and zero denominators are skipped. A non-flagged result can still involve uncertainty. Reported p-values assume independent observations and choices set before inspection.

## Rerunning an investigation

Keep the original baseline, cases, group definitions and review rules fixed. Change one condition, save the candidate decisions in a new paired CSV and run ScoreDelta into a fresh folder. Inspect the counts and skipped checks alongside the score. If you chose a fix after inspecting results, evaluate again on fresh data before a release decision.
