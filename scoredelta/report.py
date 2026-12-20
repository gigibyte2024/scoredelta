"""Write the browser report and JSON from the same comparison."""

import json

from jinja2 import Environment, PackageLoader, StrictUndefined


def percent(value):
    return "N/A" if value is None else f"{value:.2%}"


def render(report):
    env = Environment(
        loader=PackageLoader("scoredelta", ""),
        autoescape=True,
        undefined=StrictUndefined,
    )
    env.filters["pct"] = percent
    return env.get_template("report.html").render(report=report)


def write_report(report, folder, source):
    files = {
        folder / "report.html": render(report),
        folder / "summary.json": json.dumps(report, indent=2, allow_nan=False) + "\n",
    }
    folder.mkdir(parents=True, exist_ok=True)
    for path in files:
        if path.is_symlink() or (
            path.exists() and (not path.is_file() or path.samefile(source))
        ):
            raise ValueError(
                f"Cannot safely write {path}. Choose another output directory."
            )
    for path, content in files.items():
        path.write_text(content, encoding="utf-8")
