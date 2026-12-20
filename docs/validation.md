# Validation notes

## What the search does

An ordinary comparison uses all rows. In discovery mode ScoreDelta sorts independent cases by a SHA-256 digest of their IDs. The first half trains the trees. The remainder is reserved for every reported score and statistical test, including the overall result. Sorting makes the split stable under row reordering. It does not isolate related users or time periods. Use one independent case per row.

For each discovery field, the training half supplies the allowed categories. One depth-two regression tree learns where correctness drops across all cases. A second tree uses only actual positives to learn where recall drops. A new error has a target of +1, a correction has -1 and an unchanged outcome has 0. Minimum leaf sizes follow the corresponding metric settings.

ScoreDelta ranks leaves with positive average loss by mean loss multiplied by the square root of leaf size. This heuristic balances larger groups against larger drops. It retains up to three distinct rules and skips simple categories already requested with `--group`. Only the held-out data determines whether a rule triggers review. Exact paired tests and Holm correction apply to all eligible checks together.

A held-out category absent from training cannot satisfy a condition on that field. Rules with no matching cases are listed without tests. A rule can describe the same population as another rule when fields are correlated. Group counts can overlap.

## Simulation

Run from the repository root after installation:

```sh
python benchmarks/run.py --runs 30
```

For each seed from 0 through 29, generate 9,000 independent cases with three equally likely visitor categories, three device categories, two day categories and a 35% positive probability. Each pair of models shares 12% errors, with 3% additional wins and 3% additional losses in expectation. The planted scenario adds 12 percentage points of missed positives only for new mobile visitors. Controls use the same seeds without the added errors.

Each method evaluates the same 4,500 held-out cases. Each includes overall checks and applies Holm correction within its own family. The named method adds eight individual categories, exhaustive pairs add 21 two-field combinations, and discovery adds at most three learned groups. No method receives the target name. Only the two latter methods can report the exact intersection.

| Method | Planted runs with any flag | Exact target flagged | Control runs with any flag |
| --- | ---: | ---: | ---: |
| Overall | 0/30 | Ineligible | 0/30 |
| Named categories | 12/30 | Ineligible | 0/30 |
| All pairs | 23/30 | 22/30 | 1/30 |
| Discovery | 25/30 | 23/30 | 0/30 |

Counts are runs, not numbers of flags. A hit requires a review on either metric for the exact group. A flag elsewhere is not a hit. The discovery method missed the exact target in seven runs. In seed 0 it proposed the correct rule, but the recall drop was inconclusive on the holdout. Seed 1 illustrates a confirmed drop.

These runs are a controlled demonstration. The difference of one exact hit versus exhaustive pairs does not establish superiority, and zero flags in 30 controls does not imply zero false alarms. An exhaustive comparison is a good option for a few prespecified groups. Small groups, weak effects and interactions without a useful first split are hard for the trees. More independent datasets are needed to estimate generalization.

Reference run on Python 3.13.6, scikit-learn 1.10.0, NumPy 2.5.5 and SciPy 1.18.1. Tied splits may vary by library version.

## Existing shopping examples

The full-data threshold example retains the original new visitor recall drop of 5.81 points with adjusted p = 0.01171875. Running discovery on the separate tree versus forest example learns a returning visitor rule. Its recall fell 26.62 points among the held-out returning visitors. This differs from the full-data estimate because the report uses only the confirmation split.

The shopping examples are retrospective. Repeatedly tuning the input columns, models or thresholds against these reports makes the confirmation results exploratory. Use fresh data for a release decision.
