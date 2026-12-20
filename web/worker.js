// Each comparison gets its own in-memory filesystem, never a server upload.
const base = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/";
let runtime;

async function start() {
  importScripts(base + "pyodide.js");
  const py = await loadPyodide({ indexURL: base });
  const response = await fetch("engine.zip");
  if (!response.ok) throw Error("Could not load the review engine.");
  py.unpackArchive(await response.arrayBuffer(), "zip");
  await py.loadPackage(["scipy", "jinja2"]);
  py.runPython(`
import csv, json
from pathlib import Path
from scoredelta.analysis import analyze
from scoredelta.review import Policy
from scoredelta.report import render

def review_file(settings):
    path = Path("input.csv")
    try:
        args = json.loads(settings)
        policy = Policy(**args.pop("policy"))
        # Keep rendered browser tables small. The CLI has no display cap.
        with path.open(encoding="utf-8-sig", newline="") as f:
            levels = {k:set() for k in args["groups"]}
            for i,row in enumerate(csv.DictReader(f, strict=True)):
                if i >= 50000:
                    raise ValueError("Over 50,000 cases. Use the local CLI.")
                for key, values in levels.items():
                    values.add(row.get(key))
                    if len(values) > 100:
                        raise ValueError("Over 100 group values. Choose a broader category or use the CLI.")
        report = analyze(path, version=Path("VERSION").read_text(), policy=policy, **args)
        return json.dumps(dict(report=report, html=render(report)), allow_nan=False)
    except (ValueError, csv.Error) as error:
        return json.dumps(dict(error=str(error)))
    finally:
        path.unlink(missing_ok=True)
`);
  return py;
}

onmessage = async ({ data }) => {
  try {
    runtime ??= start();
    const py = await runtime;
    if (data.settings.columns.length) await py.loadPackage("scikit-learn");
    py.FS.writeFile("input.csv", new Uint8Array(data.bytes));
    const review = py.globals.get("review_file");
    try {
      postMessage(JSON.parse(review(JSON.stringify(data.settings))));
    } finally {
      review.destroy();
    }
  } catch (err) {
    console.error(err);
    postMessage({
      error: "Review engine unavailable. Check your connection, reload, or run the local CLI.",
    });
  }
};
