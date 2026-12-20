# ScoreDelta

Compare two binary classifiers on the same labeled cases. ScoreDelta reads a CSV and writes an offline HTML report and a JSON summary. Everything runs locally.

## Try it

From the project directory, using Python 3.10 or newer on macOS or Linux:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

Once installed, run the example:

```sh
scoredelta compare examples/threshold.csv --group visitor_type --out reports/threshold
```

Open `reports/threshold/report.html` in a browser. The example raises the cutoff from 0.50 to 0.60 for new visitors only. Of 4,932 predictions, 13 changed. The new setting avoids three false alarms but misses ten more purchases. Overall accuracy drops just 0.14 percentage points. New visitor recall drops 5.81 points, triggering review.

For a comparison of two different models, run:

```sh
scoredelta compare examples/original.csv --group visitor_type --out reports/original
```

The candidate improves accuracy and misses more purchases. Expect two recall flags, one overall and one for returning visitors.

## Find unexpected regressions

Use `--group` for known categories. Use `--discover` to learn rules from selected categorical columns. The two modes can be combined.

```sh
scoredelta compare examples/original.csv --discover visitor_type --out reports/discovery
```

Discovery uses half the cases to learn up to three rules. It reports **all metrics on the other half**, including the overall comparison. With only a few rows, prefer named groups. Choose up to ten fields with at most 32 training categories each. Avoid identifiers, future outcomes and features created from the predictions.

For a two-field example, generate a synthetic dataset and open the resulting HTML. Choose a fresh CSV path if the example already exists.

```sh
python benchmarks/run.py --runs 2 --seed 1 --save-example reports/demo.csv
scoredelta compare reports/demo.csv --discover visitor --discover device --discover day --out reports/demo
```

The overall accuracy change is just -0.18 percentage points. For new mobile visitors, recall drops by 12.92 points. The report shows 23 additional missed positives in that group.

![Synthetic example showing the new mobile visitor rule and paired changes](docs/discovery.png)

Across 30 planted regressions, the search flagged the exact group in 23 runs. Checking every two-field combination found it in 22. See the [benchmark, controls and limitations](docs/validation.md).

## Your own predictions

Export the final decisions after applying the model cutoffs. Join by ID and confirm both exports contain the same cases before creating the CSV. ScoreDelta cannot detect cases lost during the join.

```csv
case_id,y_true,baseline,candidate,visitor_type
s101,1,1,0,new
s102,0,1,0,returning
s103,0,0,0,new
```

Use one row per independent case, a unique nonempty ID, and 0 or 1 for the observed outcome and both predictions. Use the same positive class for both models. Additional columns are optional. Repeat `--group` to examine columns separately. Blank group values form a separate group. Choose categories in advance and avoid identifiers or sensitive labels because group names appear in both reports.

## How review works

| Metric | Minimum sample | Drop needed |
| --- | ---: | ---: |
| Accuracy | 100 cases | 3 percentage points |
| Recall | 30 actual positives | 5 percentage points |

Each eligible check uses a two-sided exact McNemar test on paired outcomes. Recall uses only actual positives. Holm correction covers all eligible checks together, including the overall comparison. Adding groups can change the adjusted p-values.

A flag requires both the minimum drop and an adjusted p-value below 0.05. An inconclusive result means the drop reached the limit but the evidence fell short. Small groups and undefined metrics are skipped. A report without flags cannot establish that a model is safe to deploy.

Run `scoredelta --help` for settings. Choose thresholds before reviewing results. A successful run exits with 0 even if a metric needs review. Invalid input exits with 2. Each run replaces `report.html` and `summary.json` in its output folder. Check the exit status before using an existing report.

## Development

- `scoredelta/data.py` validates rows and counts paired decisions.
- `scoredelta/discovery.py` learns shallow decision trees on a separate split.
- `scoredelta/review.py` calculates metrics and applies the review policy.
- `scoredelta/report.py` writes both outputs using the HTML template.
- `scoredelta/cli.py` handles command options and runs the comparison.

Run the tests with `python -m unittest discover -s tests -v`.

## Example data

The sample files contain predictions, labels, visitor types and generated row IDs derived from [Online Shoppers Purchasing Intention](https://doi.org/10.24432/C5F88Q) by C. Sakar and Y. Kastro, UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The cutoff change is simulated. The examples illustrate the rules and are not a production benchmark.

To regenerate the CSVs, save the original UCI archive as `shop.zip` in the project root. Run `python examples/reproduce.py` with pandas, NumPy and scikit-learn installed. The reference run used Python 3.13, pandas 3.1.2, NumPy 2.5.5 and scikit-learn 1.10.0. These extra packages are only needed to rebuild the data.
