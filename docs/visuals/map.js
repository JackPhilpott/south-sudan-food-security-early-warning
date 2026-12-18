// The county map that plays through the six test rounds (decisions D21, B17). Everything shown
// is read from data/map.json, which scripts/build_visual_data.py writes from the test run's
// outputs: a historical backtest, never a current forecast (D5).
import * as V from "./style/jp-viz.js";

const SVG = "http://www.w3.org/2000/svg";
const $ = (id) => document.getElementById(id);
const svgEl = (tag, attrs = {}) => {
  const n = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  return n;
};
const pct = (p) => `${Math.round(p * 100)}%`;
const count = (x) => (Number.isInteger(x) ? String(x) : x.toFixed(1));
const longDate = (iso) => {
  if (!iso) return "";
  const [y, m, d] = iso.split("-");
  return `${+d} ${V.monthName(`${y}-${m}`)} ${y}`;
};
const reduced = V.reducedMotion();

const data = await fetch("data/map.json").then((r) => r.json());
const { meta, rounds, counties } = data;

// Classes of the model's forecast: the flag cut is one of the breaks where it falls between
// the fixed ones, so "flagged" reads straight off the fill.
const cut = meta.cut;
const breaks = cut > 0.21 && cut < 0.42 ? [0.1, 0.2, cut, 0.45] : [0.1, 0.2, 0.3, 0.45];
const colors = V.steps(V.ramps.water, breaks.length + 1);
const fillFor = (p) => colors[V.classify(p, breaks)];

// --- the SVG --------------------------------------------------------------------------------
const svg = $("map");
svg.setAttribute("viewBox", meta.viewbox.join(" "));
const defs = svgEl("defs");
const pattern = svgEl("pattern", {
  id: "hatch",
  patternUnits: "userSpaceOnUse",
  width: 9,
  height: 9,
  patternTransform: "rotate(45)",
});
// Two-tone hatch: an ink line beside a surface line, so it reads on the lightest and the darkest fill.
pattern.append(svgEl("line", { x1: 1, y1: 0, x2: 1, y2: 9, stroke: "var(--viz-ink)", "stroke-width": 1.6, opacity: 0.7 }));
pattern.append(svgEl("line", { x1: 2.8, y1: 0, x2: 2.8, y2: 9, stroke: "var(--viz-surface)", "stroke-width": 1.4, opacity: 0.8 }));
// Counties already in phase 4+ are not at risk: a neutral fill with a fine dot pattern, so they
// cannot be read as a low forecast (D22).
const off = svgEl("pattern", { id: "off", patternUnits: "userSpaceOnUse", width: 7, height: 7 });
off.append(svgEl("rect", { width: 7, height: 7, fill: "var(--map-off)" }));
const offDot = svgEl("circle", { cx: 3.5, cy: 3.5, r: 1.1, fill: "var(--map-off-dot)" });
offDot.style.opacity = "var(--map-off-dot-opacity)";
off.append(offDot);
defs.append(pattern, off);
svg.append(defs);
const gFill = svgEl("g", { id: "fills" });
const gHatch = svgEl("g", { id: "hatches" });
const gDots = svgEl("g", { id: "dots" });
svg.append(gFill, gHatch, gDots);

const byCode = new Map();
for (const c of counties) {
  const path = svgEl("path", { d: c.d, class: "county", tabindex: 0, role: "img" });
  const hatch = svgEl("path", { d: c.d, class: "hatch", fill: "url(#hatch)", opacity: 0 });
  const dot = svgEl("circle", { class: "dot", cx: c.cx, cy: c.cy, r: 6, display: "none" });
  gFill.append(path);
  gHatch.append(hatch);
  gDots.append(dot);
  byCode.set(c.code, { ...c, path, hatch, dot });
}

const drawnScale = () => svg.getBoundingClientRect().width / meta.viewbox[2] || 1;
function sizeDots() {
  const scale = drawnScale();
  for (const c of byCode.values()) {
    c.dot.setAttribute("r", (4.6 / scale).toFixed(2));
    c.dot.setAttribute("stroke-width", (2 / scale).toFixed(2));
  }
}
new ResizeObserver(sizeDots).observe(svg);

// --- rounds ---------------------------------------------------------------------------------
let current = 0;
const scrub = $("scrub");
const roundsBox = $("rounds");
rounds.forEach((r, i) => {
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = V.monthShort(r.round);
  b.setAttribute("aria-pressed", "false");
  b.addEventListener("click", () => {
    stop();
    show(i);
  });
  roundsBox.append(b);
});

const tip = V.tooltip($("figwrap"));
const describe = (c, row) =>
  row
    ? [
        { strong: c.name },
        { name: c.state },
        `Model: ${pct(row.p)} chance${row.flag ? ", flagged" : ""}`,
        `FEWS NET: projected phase ${row.ml2}${row.ml2 >= 4 ? ", flagged" : ""}`,
        row.y ? "Entered phase 4+ at the next round" : "Did not enter phase 4+",
      ]
    : [{ strong: c.name }, { name: c.state }, "Already in phase 4+ at the forecast round: not at risk"];

function show(i) {
  current = i;
  const R = rounds[i];
  scrub.value = String(i);
  [...roundsBox.children].forEach((b, j) => b.setAttribute("aria-pressed", String(j === i)));
  for (const c of byCode.values()) {
    const row = R.counties[c.code];
    c.path.style.fill = row ? fillFor(row.p) : "url(#off)";
    c.hatch.style.opacity = row && row.ml2 >= 4 ? 1 : 0;
    c.dot.setAttribute("display", row && row.y ? "inline" : "none");
    const lines = describe(c, row);
    c.path.setAttribute("aria-label", lines.map((l) => l.strong ?? l.name ?? l).join(". "));
    c.path.onpointermove = (e) => {
      const b = $("figwrap").getBoundingClientRect();
      tip.show(e.clientX - b.left, e.clientY - b.top, lines);
    };
    c.path.onpointerleave = () => tip.hide();
    c.path.onfocus = () => {
      const scale = drawnScale();
      tip.show(c.cx * scale, c.cy * scale, lines);
    };
    c.path.onblur = () => tip.hide();
  }
  $("maptitle").textContent = `${V.monthLong(R.round)} round: the model's forecast, FEWS NET's projection and the counties that entered phase 4+`;
  const stat = $("stat");
  stat.replaceChildren();
  const add = (text, strong = false) => {
    const n = document.createElement(strong ? "b" : "span");
    n.textContent = text;
    stat.append(n);
  };
  add(`${V.monthLong(R.round)} round`, true);
  add(`, forecast made at the ${V.monthLong(R.forecast_round)} round and issued by the end of ${V.monthLong(R.issue_month)} · `);
  add(`${R.at_risk} at-risk counties, `);
  add(`${R.entries} entered phase 4+`, true);
  add(` · model flagged ${count(R.model_flags)}, caught ${count(R.model_hits)} · FEWS NET flagged ${R.fewsnet_flags}, caught ${R.fewsnet_hits}`);
  const cav = $("caveat");
  if (R.outlook === "late") {
    cav.hidden = false;
    cav.replaceChildren();
    const t = document.createElement("span");
    t.className = "tag";
    t.textContent = "Timing caveat";
    const p = document.createElement("div");
    p.textContent = `FEWS NET's ${V.monthLong(R.forecast_round)} Outlook came out on ${longDate(R.outlook_published)}, after the issue date (end of ${V.monthLong(R.issue_month)}): neither this forecast nor FEWS NET's projection could have been issued on time.`;
    cav.append(t, p);
  } else {
    cav.hidden = true;
  }
  if (!$("table").hidden) renderTable();
}

scrub.addEventListener("input", () => {
  stop();
  show(+scrub.value);
});

// Play: one round every 2.4 s, started by the reader, never on its own.
let timer = null;
const playBtn = $("play");
function stop() {
  if (timer) clearInterval(timer);
  timer = null;
  playBtn.setAttribute("aria-pressed", "false");
  playBtn.textContent = "Play";
}
playBtn.addEventListener("click", () => {
  if (timer) return stop();
  playBtn.setAttribute("aria-pressed", "true");
  playBtn.textContent = "Pause";
  timer = setInterval(() => show((current + 1) % rounds.length), reduced ? 3200 : 2400);
});

// --- legend ---------------------------------------------------------------------------------
const legend = V.legend({
  title: "The model's forecast: chance of entering phase 4+ at the next round",
  colors,
  ticks: breaks.map((b) => pct(b)),
  keys: [{ shape: "dot", color: "var(--viz-ink)", label: "entered phase 4+ at the next round" }],
});
const offKey = document.createElement("span");
offKey.className = "viz-key";
const osw = svgEl("svg", { width: 14, height: 14, "aria-hidden": "true" });
osw.append(svgEl("rect", { width: 14, height: 14, rx: 2, fill: "url(#off)", stroke: "var(--viz-border)" }));
const offLabel = document.createElement("span");
offLabel.textContent = "already in phase 4+ at the forecast round, not at risk";
offKey.append(osw, offLabel);
legend.insertBefore(offKey, legend.querySelector(".viz-key"));
const hatchKey = document.createElement("span");
hatchKey.className = "viz-key";
const sw = svgEl("svg", { width: 14, height: 14, "aria-hidden": "true" });
sw.append(svgEl("rect", { width: 14, height: 14, rx: 2, fill: "var(--viz-nodata)", stroke: "var(--viz-border)" }));
sw.append(svgEl("rect", { width: 14, height: 14, rx: 2, fill: "url(#hatch)" }));
const hatchLabel = document.createElement("span");
hatchLabel.textContent = "FEWS NET projected phase 4+";
hatchKey.append(sw, hatchLabel);
legend.append(hatchKey);
const flagNote = document.createElement("span");
flagNote.textContent = `The model flags ${pct(cut)} and above: the ${meta.flags} highest of its ${meta.rows} test scores, as many as FEWS NET flagged.`;
legend.append(flagNote);
$("legend").append(legend);

// --- table view -----------------------------------------------------------------------------
function renderTable() {
  const R = rounds[current];
  const box = $("table");
  box.replaceChildren();
  const table = document.createElement("table");
  const head = document.createElement("tr");
  for (const h of ["County", "State", "Model forecast", "Model flag", "FEWS NET projected phase", "Entered phase 4+"]) {
    const th = document.createElement("th");
    th.textContent = h;
    if (h === "Model forecast") th.className = "n";
    head.append(th);
  }
  table.append(head);
  const rows = Object.entries(R.counties)
    .map(([code, row]) => ({ c: byCode.get(code), row }))
    .sort((a, b) => b.row.p - a.row.p);
  for (const { c, row } of rows) {
    const tr = document.createElement("tr");
    const cells = [c.name, c.state, pct(row.p), row.flag ? "flagged" : "", String(row.ml2) + (row.ml2 >= 4 ? " (flagged)" : ""), row.y ? "yes" : "no"];
    cells.forEach((v, i) => {
      const td = document.createElement("td");
      td.textContent = v;
      if (i === 2) td.className = "n";
      tr.append(td);
    });
    table.append(tr);
  }
  const cap = document.createElement("caption");
  cap.style.captionSide = "top";
  cap.style.textAlign = "left";
  cap.textContent = `${V.monthLong(R.round)} round: the ${R.at_risk} at-risk counties, highest forecast first`;
  table.prepend(cap);
  box.append(table);
  const p4 = document.createElement("p");
  p4.className = "stat";
  p4.textContent = `Already in phase 4+ at the forecast round, not at risk (${R.phase4_already.length}): ${R.phase4_already.map((code) => byCode.get(code).name).join(", ")}.`;
  box.append(p4);
}
$("tablebtn").addEventListener("click", () => {
  const box = $("table");
  box.hidden = !box.hidden;
  $("tablebtn").setAttribute("aria-pressed", String(!box.hidden));
  if (!box.hidden) renderTable();
});

// --- source line ----------------------------------------------------------------------------
$("source").textContent =
  `Model: logistic regression on open data (rainfall, vegetation, conflict, prices) plus FEWS NET's own history of the county, fixed before the test and scored once. ` +
  `Both flag ${meta.flags} of the ${meta.rows} test rows, FEWS NET's number: the model caught ${count(meta.model_hits)} of the ${meta.entries} entries, FEWS NET's projection ${meta.fewsnet_hits}. ` +
  `Classifications and projections: FEWS NET. Boundaries: COD-AB (OCHA); names and boundaries do not imply official endorsement by the United Nations, and Abyei's final status is not determined. ` +
  `Historical backtest of forecasts for February 2023 to October 2024, not a current forecast.`;

// Start on the round in ?round=YYYY-MM, else the first.
const want = new URLSearchParams(location.search).get("round");
const start = Math.max(0, rounds.findIndex((r) => r.round === want));
sizeDots();
show(start);
requestAnimationFrame(() => svg.classList.add("live"));
