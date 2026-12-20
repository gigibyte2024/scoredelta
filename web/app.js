const $ = (id) => document.getElementById(id);
const fmt = (n) => n.toLocaleString("en-US");
const pct = (n) => (n == null ? "N/A" : (n * 100).toFixed(2) + "%");
const delta = (n) => (n == null ? "N/A" : (n > 0 ? "+" : "") + n.toFixed(2));
const label = (g) =>
  g.rule ? g.value : g.column == null ? "All cases" : g.column + " = " + (g.value ?? "(missing)");
const statuses = {
  review: "Review",
  within_limit: "Within limit",
  insufficient: "Too few cases",
  undefined: "Undefined",
  inconclusive: "Inconclusive",
};
let request = 0;
let worker;
let timer;
let loadedFile;
let current;
const urls = {};

function add(parent, tag, text, css) {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  if (css) el.className = css;
  parent.append(el);
  return el;
}
function download(id, text, mime) {
  if (urls[id]) URL.revokeObjectURL(urls[id]);
  urls[id] = URL.createObjectURL(new Blob([text], { type: mime }));
  $(id).href = urls[id];
}
function row(parent, cells, css) {
  const tr = add(parent, "tr", null, css);
  cells.forEach((value) => add(tr, "td", value));
}
function renderTables() {
  $("checks").replaceChildren();
  $("errors").replaceChildren();
  for (const g of current.groups) {
    for (const c of g.checks) {
      if ($("filter").checked && c.status !== "review") continue;
      row(
        $("checks"),
        [
          label(g),
          c.metric,
          fmt(c.denominator),
          pct(c.baseline),
          pct(c.candidate),
          delta(c.delta_pp) + (c.delta_pp == null ? "" : " pp"),
          c.adjusted_p == null ? "N/A" : +c.adjusted_p.toPrecision(6),
          statuses[c.status],
        ],
        c.status,
      );
    }
    const pair = (key, format) => format(g.baseline[key]) + " → " + format(g.candidate[key]);
    row($("errors"), [
      label(g),
      fmt(g.positives),
      pair("fn", fmt),
      pair("fp", fmt),
      pair("precision", pct),
      pair("false_positive_rate", pct),
    ]);
  }
  $("empty").hidden = !!$("checks").children.length;
}
function display(r, html, title) {
  current = r;
  const overall = r.groups[0],
    cfg = r.settings;
  $("source").textContent = title + "  /  " + cfg.baseline_id + " → " + cfg.candidate_id;
  $("decision").textContent = {
    review: "Review requested",
    no_configured_flag: "No configured flag",
    insufficient_evidence: "Insufficient evidence",
  }[r.decision];
  for (const id of ["deck", "chart", "notes"]) $(id).replaceChildren();
  for (const [key, value] of [
    ["Cases evaluated", fmt(overall.cases)],
    ["Accuracy change", delta(overall.checks[0].delta_pp) + " pp"],
    ["Recall change", overall.positives ? delta(overall.checks[1].delta_pp) + " pp" : "N/A"],
    ["Checks flagged", r.flags + " of " + r.eligible_tests],
  ])
    add(add($("deck"), "div", key), "strong", value);
  const all = r.groups.flatMap((g) => g.checks.map((c) => ({ g, c })));
  const changes = all
    .filter(({ c }) => c.adjusted_p != null)
    .sort((a, b) => Math.abs(b.c.delta_pp) - Math.abs(a.c.delta_pp))
    .slice(0, 6);
  const scale = Math.max(1, ...changes.map(({ c }) => Math.abs(c.delta_pp)));
  for (const { g, c } of changes) {
    const bar = add($("chart"), "div", null, "bar");
    add(bar, "span", label(g) + " · " + c.metric);
    const fill = add(add(bar, "div", null, "track"), "i", null, c.delta_pp < 0 ? "loss" : "");
    const width = (Math.abs(c.delta_pp) * 50) / scale;
    fill.style.width = width + "%";
    fill.style.left = (c.delta_pp < 0 ? 50 - width : 50) + "%";
    add(bar, "b", delta(c.delta_pp));
  }
  if (!changes.length) add($("chart"), "p", "No checks meet the sample requirements.");
  if (r.discovery)
    add(
      $("notes"),
      "p",
      fmt(r.discovery.training_cases) +
        " cases trained the trees. The results use " +
        fmt(r.discovery.heldout_cases) +
        " separate cases. " +
        r.discovery.rules.length +
        " rules proposed.",
    );
  const issues = all.filter(({ c }) => c.status === "review");
  for (const { g, c } of issues.slice(0, 3)) {
    const line = add($("notes"), "p");
    add(line, "strong", label(g) + " · " + c.metric);
    add(line, "br");
    line.append(
      pct(c.baseline) +
        " → " +
        pct(c.candidate) +
        ". " +
        (c.metric === "recall" ? "Missed positives" : "Errors") +
        " changed from " +
        (c.metric === "recall" ? g.baseline.fn : g.baseline.fn + g.baseline.fp) +
        " to " +
        (c.metric === "recall" ? g.candidate.fn : g.candidate.fn + g.candidate.fp) +
        ".",
    );
  }
  if (!issues.length)
    add(
      $("notes"),
      "p",
      "No confirmed drop met both review thresholds. Check skipped and inconclusive results before deciding.",
    );
  if (issues.length > 3)
    add($("notes"), "p", "See the table for " + (issues.length - 3) + " more flags.");
  for (const warning of r.warnings) add($("notes"), "p", warning);
  $("filter").checked = false;
  renderTables();
  $("policy").textContent =
    "Review at a drop of " +
    cfg.accuracy_drop +
    " pp in accuracy (" +
    cfg.min_cases +
    " cases) or " +
    cfg.recall_drop +
    " pp in recall (" +
    cfg.min_positives +
    " positives), with Holm-adjusted p below " +
    cfg.alpha +
    ". Download HTML for paired counts and review details.";
  download("html", html, "text/html");
  download("json", JSON.stringify(r, null, 2), "application/json");
  $("notice").hidden = true;
  $("result").hidden = false;
}
async function sample() {
  const id = ++request;
  const name = $("sample").value;
  $("result").hidden = true;
  $("notice").hidden = false;
  $("notice").textContent = "Loading example…";
  $("csv").hidden = false;
  $("csv").href = name + ".csv";
  try {
    const [data, html] = await Promise.all(
      ["json", "html"].map(async (ext) => {
        const res = await fetch(name + "." + ext);
        if (!res.ok) throw Error();
        return res.text();
      }),
    );
    if (id === request) display(JSON.parse(data), html, "Example");
  } catch {
    if (id === request)
      $("notice").textContent = "Example unavailable. Reload or select a different example.";
  }
}
$("sample").onchange = sample;
$("filter").onchange = renderTables;
$("upload").onclick = () => $("dialog").showModal();
$("close").onclick = () => $("dialog").close();
function status(message, error = false) {
  $("status").textContent = message;
  $("status").className = error ? "error" : "";
}
function stop() {
  clearTimeout(timer);
  worker?.terminate();
  worker = null;
  $("submit").disabled = false;
  $("file").disabled = false;
}
$("dialog").onclose = stop;

$("file").onchange = async () => {
  loadedFile = null;
  $("fields").replaceChildren();
  const file = $("file").files[0];
  if (!file) return;
  if (file.size > 5 * 1024 * 1024)
    return status("File exceeds 5 MB. Use the local CLI for larger files.", true);
  const text = await file.slice(0, 65536).text();
  if (file !== $("file").files[0]) return;
  const header = text.split(/[\r\n]/, 1)[0];
  if (header.length > 4096) return status("Header is too long for this demo. Use the local CLI.", true);
  const names = header
    .split(/,(?=(?:[^"]*"[^"]*")*[^"]*$)/)
    .map((s) => s.replace(/^"(.*)"$/, "$1").replaceAll('""', '"'));
  if (names.length > 64) return status("For more than 64 columns, use the CLI.", true);
  const required = ["case_id", "y_true", "baseline", "candidate"];
  const missing = required.filter((k) => !names.includes(k));
  if (missing.length) return status("Missing columns: " + missing.join(", "), true);
  if (new Set(names).size !== names.length || names.some((x) => !x.trim()))
    return status("Give every column a unique, nonempty name.", true);
  for (const col of names.filter((k) => !required.includes(k))) {
    const line = add($("fields"), "div");
    add(line, "b", col);
    for (const type of ["Group", "Discover"]) {
      const label = add(line, "label");
      const box = add(label, "input");
      box.type = "checkbox";
      box.name = type;
      box.value = col;
      label.append(" " + type);
    }
  }
  loadedFile = file;
  status("Choose only categorical fields. Leave all boxes clear for an overall comparison.");
};

$("form").onsubmit = async (event) => {
  event.preventDefault();
  if (!loadedFile) return status("Select a valid paired CSV to continue.", true);
  const f = new FormData($("form"));
  const policy = {};
  for (const key of ["min_cases", "min_positives", "accuracy_drop", "recall_drop", "alpha"])
    policy[key] = Number(f.get(key));
  const settings = {
    policy,
    groups: f.getAll("Group"),
    columns: f.getAll("Discover"),
    excluded: Number(f.get("excluded")),
  };
  for (const key of ["baseline_id", "candidate_id", "baseline_cutoff", "candidate_cutoff"])
    settings[key] = f.get(key).trim();
  $("submit").disabled = true;
  $("file").disabled = true;
  status("Loading the analysis engine and checking cases locally. The first review may take a minute.");
  const bytes = await loadedFile.arrayBuffer();
  if (!$("dialog").open) return stop();
  worker = new Worker("worker.js");
  worker.onerror = () => {
    stop();
    status("The browser could not start the analysis engine. Try the CLI.", true);
  };
  timer = setTimeout(() => {
    stop();
    status("The review timed out. Try again or use the CLI.", true);
  }, 120000);
  worker.onmessage = ({ data }) => {
    stop();
    if (data.error) return status(data.error, true);
    ++request;
    $("sample").value = "custom";
    $("csv").hidden = true;
    display(data.report, data.html, "Your CSV");
    status("Comparison complete. Change settings to run again.");
    $("dialog").close();
  };
  worker.postMessage({ bytes, settings }, [bytes]);
};
sample();
