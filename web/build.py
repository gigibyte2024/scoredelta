"""Build a static site with a copy of the Python engine and example reports."""

import json
from importlib.metadata import version
from pathlib import Path
from shutil import copyfile
from zipfile import ZIP_DEFLATED, ZipFile

from scoredelta.analysis import analyze
from scoredelta.report import render
from scoredelta.review import Policy

site = Path("dist/site")
site.mkdir(exist_ok=True, parents=True)
for name in ("index.html", "style.css", "app.js", "worker.js"):
    copyfile(Path("web") / name, site / name)
with ZipFile(site / "engine.zip", "w", ZIP_DEFLATED) as archive:
    for source in Path("scoredelta").iterdir():
        if source.suffix in (".py", ".html"):
            archive.write(source)
    archive.writestr("VERSION", version("scoredelta"))

for name in ("threshold", "original", "interaction"):
    source = Path("examples", name + ".csv")
    copyfile(source, site / source.name)
    options = {
        "threshold": dict(
            groups=["visitor_type"],
            baseline_id="Forest",
            candidate_id="Revised cutoff",
            baseline_cutoff="0.50",
            candidate_cutoff="0.60 for new visitors, 0.50 otherwise",
        ),
        "original": dict(
            groups=["visitor_type"],
            baseline_id="Decision tree",
            candidate_id="Random forest",
        ),
        "interaction": dict(
            columns=["visitor", "device", "day"],
            baseline_id="Baseline",
            candidate_id="Candidate",
        ),
    }[name]
    report = analyze(source, version=version("scoredelta"), policy=Policy(), **options)
    (site / f"{name}.json").write_text(json.dumps(report, allow_nan=False))
    (site / f"{name}.html").write_text(render(report), encoding="utf-8")
