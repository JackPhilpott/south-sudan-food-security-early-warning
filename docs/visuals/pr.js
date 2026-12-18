// Precision against recall on the test rows, with a draggable alert budget and a live bootstrap
// over the six rounds (decisions D21, B17). Data: data/rows.json, from the test run's outputs.
import * as V from "./style/jp-viz.js";

const SVG = "http://www.w3.org/2000/svg";
const $ = (id) => document.getElementById(id);
const svgEl = (tag, attrs = {}) => {
  const n = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  return n;
};
const text = (attrs, content) => {
  const t = svgEl("text", attrs);
  t.textContent = content;
  return t;
};
const pct = (p) => `${Math.round(p * 100)}%`;
const pct1 = (p) => `${(p * 100).toFixed(1)}%`;
const count = (x) => (Math.abs(x - Math.round(x)) < 1e-9 ? String(Math.round(x)) : x.toFixed(1));
const pts = (x) => `${x > 0 ? "+" : x < 0 ? "−" : ""}${Math.abs(x * 100).toFixed(1)}`;
const reduced = V.reducedMotion();
const params = new URLSearchParams(location.search);

const data = await fetch("data/rows.json").then((r) => r.json());
const { meta, rounds } = data;
const col = Object.fromEntries(data.columns.map((c, i) => [c, i]));
const ROWS = data.rows.map((r) => ({ round: r[col.round], y: r[col.y], h: r[col.h], c: r[col.c], s: r[col.s], f: r[col.fewsnet_flag] }));
const byRound = rounds.map((_, i) => ROWS.filter((r) => r.round === i));
const SERIES = [
  { key: "h", label: data.series.h, color: V.cat[0] },
  { key: "c", label: data.series.c, color: V.cat[1] },
  { key: "s", label: data.series.s, color: V.cat[2] },
];

// --- the arithmetic, as in src/ssd_ews/metrics.py: a tie at the cut is split pro rata --------
function curve(rows, key) {
  const idx = rows.map((_, i) => i).sort((a, b) => rows[b][key] - rows[a][key]);
  const n = rows.length;
  const events = rows.reduce((a, r) => a + r.y, 0);
  const out = [];
  let i = 0;
  let above = 0;
  while (i < n) {
    let j = i;
    let tieHits = 0;
    while (j < n && rows[idx[j]][key] === rows[idx[i]][key]) tieHits += rows[idx[j++]].y;
    const size = j - i;
    for (let k = i + 1; k <= j; k++) {
      const hits = above + ((k - i) * tieHits) / size;
      out.push({ k, hits, recall: hits / events, precision: hits / k });
    }
    above += tieHits;
    i = j;
  }
  return out; // out[k - 1] is the point at k flags
}
function fewsnetPoint(rows) {
  const flags = rows.reduce((a, r) => a + r.f, 0);
  const hits = rows.reduce((a, r) => a + r.f * r.y, 0);
  const events = rows.reduce((a, r) => a + r.y, 0);
  return { flags, hits, events, recall: hits / events, precision: hits / flags };
}

const N = ROWS.length;
const EVENTS = ROWS.reduce((a, r) => a + r.y, 0);
const RATE = EVENTS / N;
const CURVES = Object.fromEntries(SERIES.map((s) => [s.key, curve(ROWS, s.key)]));
const FEWS = fewsnetPoint(ROWS);
$("rowstag").textContent = `${N} at-risk county-rounds, ${EVENTS} entries`;

let k = FEWS.flags; // the alert budget
const draws = []; // the redraws so far: {picks, curves, fews, model, diff}

// --- the chart: drawn for the width it has, and again when that crosses the narrow line --------
const svg = $("chart");
const figwrap = $("figwrap");
const tip = V.tooltip(figwrap);
const diamond = (cx, cy, size) => `M${cx},${cy - size}L${cx + size},${cy}L${cx},${cy + size}L${cx - size},${cy}Z`;
let G = null; // the current drawing's geometry and the marks that move

function draw() {
  const narrow = figwrap.getBoundingClientRect().width < 560;
  if (G && G.narrow === narrow) return;
  const W = narrow ? 420 : 760;
  const H = narrow ? 400 : 540;
  const M = narrow ? { l: 44, r: 12, t: 14, b: 44 } : { l: 58, r: 18, t: 16, b: 50 };
  const fs = 12;
  const step = narrow ? 0.25 : 0.2;
  let top = Math.max(FEWS.precision, ...SERIES.flatMap((s) => CURVES[s.key].slice(4).map((p) => p.precision)));
  top = Math.min(1, Math.ceil(top * 11.5) / 10);
  const x = (r) => M.l + r * (W - M.l - M.r);
  const y = (p) => H - M.b - (p / top) * (H - M.t - M.b);
  const pathD = (ps) => ps.map((p, i) => `${i ? "L" : "M"}${x(p.recall).toFixed(1)},${y(p.precision).toFixed(1)}`).join("");

  svg.replaceChildren();
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const gGrid = svgEl("g");
  const gGhost = svgEl("g", { "aria-hidden": "true" });
  const gLines = svgEl("g");
  const gMarks = svgEl("g");
  const gHover = svgEl("g", { "aria-hidden": "true" });
  svg.append(gGrid, gGhost, gLines, gMarks, gHover);

  for (let v = 0; v <= 1 + 1e-9; v += step) {
    gGrid.append(svgEl("line", { x1: x(v), x2: x(v), y1: y(0), y2: y(top), stroke: "var(--viz-grid)", "stroke-width": 1 }));
    gGrid.append(text({ x: x(v), y: y(0) + 16, "text-anchor": "middle", fill: "var(--viz-ink-2)", "font-size": fs }, pct(v)));
  }
  for (let v = 0; v <= top + 1e-9; v += step) {
    gGrid.append(svgEl("line", { x1: x(0), x2: x(1), y1: y(v), y2: y(v), stroke: "var(--viz-grid)", "stroke-width": 1 }));
    gGrid.append(text({ x: x(0) - 7, y: y(v) + 4, "text-anchor": "end", fill: "var(--viz-ink-2)", "font-size": fs }, pct(v)));
  }
  gGrid.append(svgEl("line", { x1: x(0), x2: x(1), y1: y(0), y2: y(0), stroke: "var(--viz-axis)", "stroke-width": 1 }));
  gGrid.append(svgEl("line", { x1: x(0), x2: x(0), y1: y(0), y2: y(top), stroke: "var(--viz-axis)", "stroke-width": 1 }));
  gGrid.append(
    text(
      { x: x(0.5), y: H - 8, "text-anchor": "middle", fill: "var(--viz-ink)", "font-size": fs + 1 },
      narrow ? `Recall: share of the ${EVENTS} entries flagged` : `Recall: share of the ${EVENTS} entries that were flagged`
    )
  );
  const ylx = narrow ? 12 : 14;
  gGrid.append(
    text(
      { x: ylx, y: y(top / 2), "text-anchor": "middle", fill: "var(--viz-ink)", "font-size": fs + 1, transform: `rotate(-90 ${ylx} ${y(top / 2)})` },
      narrow ? "Precision: share of flags right" : "Precision: share of flags that were right"
    )
  );
  // No skill: flags given at random are right at the event rate.
  gGrid.append(svgEl("line", { x1: x(0), x2: x(1), y1: y(RATE), y2: y(RATE), stroke: "var(--viz-ink-2)", "stroke-width": 1.5, "stroke-dasharray": "6 4" }));
  gGrid.append(
    text({ x: x(1) - 4, y: y(RATE) + fs + 3, "text-anchor": "end", fill: "var(--viz-ink-2)", "font-size": fs }, narrow ? `no skill, ${pct(RATE)}` : `no skill: the event rate, ${pct(RATE)}`)
  );

  for (const s of SERIES) {
    gLines.append(svgEl("path", { d: pathD(CURVES[s.key]), fill: "none", stroke: s.color, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }));
  }
  // FEWS NET's own projection: one point.
  gMarks.append(svgEl("path", { d: diamond(x(FEWS.recall), y(FEWS.precision), 7), fill: "var(--viz-ink)", stroke: "var(--viz-surface)", "stroke-width": 2 }));
  gMarks.append(text({ x: x(FEWS.recall) + 11, y: y(FEWS.precision) - 9, fill: "var(--viz-ink)", "font-size": fs + 0.5, "font-weight": 600 }, `FEWS NET: ${pct(FEWS.recall)}`));
  // The sliding dots and their labels.
  const dots = {};
  for (const s of SERIES) {
    const dot = svgEl("circle", { r: 6, fill: s.color, stroke: "var(--viz-surface)", "stroke-width": 2 });
    const lab = text({ fill: "var(--viz-ink)", "font-size": fs + 0.5, "font-weight": 600, "text-anchor": "middle" }, "");
    gMarks.append(dot, lab);
    dots[s.key] = { dot, lab };
  }
  const cross = svgEl("line", { stroke: "var(--viz-ink-2)", "stroke-width": 1, y1: y(0), y2: y(top), display: "none" });
  gHover.append(cross);
  const ALL = SERIES.flatMap((s) => CURVES[s.key].map((p) => ({ s, p, px: x(p.recall), py: y(p.precision) })));
  G = { narrow, W, H, x, y, pathD, gGhost, dots, cross, ALL };
  for (const d of draws) drawGhost(d, false);
  placeDots();
}

function placeDots() {
  for (const s of SERIES) {
    const p = CURVES[s.key][k - 1];
    const { dot, lab } = G.dots[s.key];
    dot.setAttribute("cx", G.x(p.recall));
    dot.setAttribute("cy", G.y(p.precision));
    lab.setAttribute("x", G.x(p.recall));
    lab.setAttribute("y", G.y(p.precision) - 11);
    lab.textContent = pct(p.recall);
  }
}

// A redraw leaves two ghosts: the final model's curve and FEWS NET's point (D22).
function drawGhost(d, animate) {
  const g = G.gGhost;
  const p = svgEl("path", { d: G.pathD(d.curves.h), fill: "none", stroke: SERIES[0].color, "stroke-width": 1.2, "stroke-linejoin": "round" });
  p.style.opacity = animate ? "0" : "0.18";
  g.append(p);
  if (animate) {
    requestAnimationFrame(() => {
      p.style.transition = reduced ? "none" : "opacity 0.5s ease";
      p.style.opacity = "0.18";
    });
  }
  g.append(svgEl("path", { d: diamond(G.x(d.fews.recall), G.y(d.fews.precision), 5), fill: "var(--viz-ink)", opacity: 0.25 }));
  while (g.children.length > 2 * 40) g.firstChild.remove(); // the last 40 redraws stay visible
}

draw();
new ResizeObserver(() => draw()).observe(figwrap);

// --- the alert budget -----------------------------------------------------------------------
const slider = $("k");
slider.max = String(N);
slider.value = String(FEWS.flags);

// --- the entry strips: one dot per entry, filled when the forecast caught it at this budget -------
// FEWS NET's projection has one operating point, so its strip stays at its own 71 flags.
const STRIPS = [
  { key: "h", name: "Final model", color: SERIES[0].color, fixed: null },
  { key: "fews", name: "FEWS NET's own projection", color: V.ink, fixed: FEWS },
];
const stripEls = {};
for (const s of STRIPS) {
  const box = document.createElement("div");
  box.className = "strip";
  const head = document.createElement("div");
  head.className = "strip-head";
  const name = document.createElement("span");
  name.className = "strip-name";
  name.textContent = s.name;
  const cnt = document.createElement("span");
  cnt.className = "strip-count";
  head.append(name, cnt);
  const dots = document.createElement("div");
  dots.className = "dots";
  dots.style.setProperty("--c", s.color);
  dots.setAttribute("role", "img");
  for (let i = 0; i < EVENTS; i++) dots.append(document.createElement("i"));
  box.append(head, dots);
  $("strips").append(box);
  stripEls[s.key] = { cnt, dots };
}
function renderStrips() {
  for (const s of STRIPS) {
    const flags = s.fixed ? s.fixed.flags : k;
    const hits = s.fixed ? s.fixed.hits : CURVES.h[k - 1].hits;
    const { cnt, dots } = stripEls[s.key];
    [...dots.children].forEach((d, i) => d.classList.toggle("on", i < Math.round(hits)));
    const fa = flags - hits;
    cnt.textContent = `${flags} flags${s.fixed ? " (its own number)" : ""}: ${count(hits)} of ${EVENTS} entries caught, ${count(fa)} false alarm${fa === 1 ? "" : "s"}`;
    dots.setAttribute("aria-label", `${count(hits)} of ${EVENTS} entries caught`);
  }
}

function renderK() {
  $("kout").textContent = `${k} of ${N} (${pct1(k / N)})${k === FEWS.flags ? ": as many as FEWS NET flagged" : ""}`;
  placeDots();
  renderStrips();
  const box = $("atk");
  box.replaceChildren();
  const table = document.createElement("table");
  const head = document.createElement("tr");
  for (const h of ["Forecast", "Flags", "Entries caught", "Recall", "False alarms", "Precision"]) {
    const th = document.createElement("th");
    th.textContent = h;
    if (h !== "Forecast") th.className = "n";
    head.append(th);
  }
  table.append(head);
  const rows = [
    ...SERIES.map((s) => {
      const p = CURVES[s.key][k - 1];
      return [s.label, String(k), `${count(p.hits)} of ${EVENTS}`, pct1(p.recall), count(k - p.hits), pct1(p.precision)];
    }),
    ["FEWS NET's own projection", String(FEWS.flags), `${FEWS.hits} of ${EVENTS}`, pct1(FEWS.recall), count(FEWS.flags - FEWS.hits), pct1(FEWS.precision)],
  ];
  for (const r of rows) {
    const tr = document.createElement("tr");
    r.forEach((v, i) => {
      const td = document.createElement("td");
      td.textContent = v;
      if (i) td.className = "n";
      tr.append(td);
    });
    table.append(tr);
  }
  box.append(table);
}
slider.addEventListener("input", () => {
  k = +slider.value;
  renderK();
});
$("kfews").addEventListener("click", () => {
  k = FEWS.flags;
  slider.value = String(k);
  renderK();
});

// --- hover: the nearest point on any curve ----------------------------------------------------
svg.addEventListener("pointermove", (e) => {
  const b = svg.getBoundingClientRect();
  const sx = ((e.clientX - b.left) / b.width) * G.W;
  const sy = ((e.clientY - b.top) / b.height) * G.H;
  let best = null;
  let bd = Infinity;
  for (const q of G.ALL) {
    const d = (q.px - sx) ** 2 + (q.py - sy) ** 2;
    if (d < bd) {
      bd = d;
      best = q;
    }
  }
  const reach = 40 * (G.W / 760);
  if (!best || bd > reach ** 2) {
    tip.hide();
    G.cross.setAttribute("display", "none");
    return;
  }
  G.cross.setAttribute("x1", best.px);
  G.cross.setAttribute("x2", best.px);
  G.cross.setAttribute("display", "inline");
  const fb = figwrap.getBoundingClientRect();
  tip.show(e.clientX - fb.left, e.clientY - fb.top, [
    { strong: `${pct(best.p.recall)} recall` },
    { name: best.s.label },
    `${best.p.k} flagged: ${count(best.p.hits)} of ${EVENTS} entries, precision ${pct(best.p.precision)}`,
  ]);
});
svg.addEventListener("pointerleave", () => {
  tip.hide();
  G.cross.setAttribute("display", "none");
});

// --- legend ---------------------------------------------------------------------------------
const legend = $("legend");
for (const s of SERIES) {
  const key = document.createElement("span");
  key.className = "viz-key";
  const line = document.createElement("i");
  line.className = "key-line";
  line.style.background = s.color;
  const t = document.createElement("span");
  t.textContent = s.label;
  key.append(line, t);
  legend.append(key);
}
const fk = document.createElement("span");
fk.className = "viz-key";
const dm = document.createElement("i");
dm.className = "key-diamond";
const ft = document.createElement("span");
ft.textContent = `FEWS NET's own projection (${FEWS.flags} flags)`;
fk.append(dm, ft);
legend.append(fk);

// --- the live bootstrap: redraw the six rounds ----------------------------------------------
// ?seed=N makes the redraws repeatable (used for the screenshots); otherwise they differ each visit.
const seedParam = params.get("seed");
let seed = seedParam === null ? Date.now() >>> 0 : +seedParam >>> 0;
const random = () => {
  // mulberry32
  seed = (seed + 0x6d2b79f5) >>> 0;
  let t = seed;
  t = Math.imul(t ^ (t >>> 15), t | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};
function redraw() {
  const picks = Array.from({ length: rounds.length }, () => Math.floor(random() * rounds.length));
  const rows = picks.flatMap((i) => byRound[i]);
  const curves = { h: curve(rows, "h") };
  const fews = fewsnetPoint(rows);
  const model = curves.h[fews.flags - 1];
  const d = { picks, curves, fews, model, diff: model.recall - fews.recall };
  draws.push(d);
  drawGhost(d, true);
  // The chips: which rounds this redraw used.
  const chips = $("chips");
  chips.replaceChildren();
  const counts = new Map();
  for (const i of picks) counts.set(i, (counts.get(i) || 0) + 1);
  for (const [i, c] of [...counts].sort((a, b) => a[0] - b[0])) {
    const chip = document.createElement("span");
    chip.className = "chip";
    chip.textContent = `${V.monthShort(rounds[i])}${c > 1 ? ` ×${c}` : ""}`;
    chips.append(chip);
  }
  renderBoot();
}
function quantile(arr, q) {
  const a = [...arr].sort((p, q2) => p - q2);
  const pos = (a.length - 1) * q;
  const lo = Math.floor(pos);
  const hi = Math.ceil(pos);
  return a[lo] + (a[hi] - a[lo]) * (pos - lo);
}
function renderBoot() {
  const out = $("boot");
  out.replaceChildren();
  if (!draws.length) return;
  const last = draws[draws.length - 1];
  const add = (content, strong = false) => {
    const n = document.createElement(strong ? "b" : "span");
    n.textContent = content;
    out.append(n);
  };
  add(`This redraw: FEWS NET flagged ${last.fews.flags} and caught ${pct(last.fews.recall)}; the final model, flagging ${last.fews.flags}, caught ${pct(last.model.recall)}: ${pts(last.diff)} points. `);
  const diffs = draws.map((d) => d.diff);
  const c = meta.committed["lr_history|recall_minus_ml2"];
  if (draws.length >= 10) {
    add(`Over ${draws.length} redraws the difference ran from ${pts(quantile(diffs, 0.05))} to ${pts(quantile(diffs, 0.95))} points (middle 90%). `, true);
  } else {
    add(`${draws.length} redraw${draws.length > 1 ? "s" : ""} so far: ${diffs.map(pts).join(", ")}. `);
  }
  add(`On the six rounds as they happened: ${pts(c.estimate)} points, and from 2,000 resamples ${pts(c.low)} to ${pts(c.high)}.`);
}
$("redraw").addEventListener("click", redraw);
$("redraw25").addEventListener("click", () => {
  for (let i = 0; i < 25; i++) redraw();
});
$("clear").addEventListener("click", () => {
  draws.length = 0;
  G.gGhost.replaceChildren();
  $("chips").replaceChildren();
  renderBoot();
});

// --- table view: recall and precision along each curve --------------------------------------
function renderTable() {
  const box = $("table");
  box.replaceChildren();
  const ks = new Set([...Array.from({ length: Math.floor(N / 15) }, (_, i) => (i + 1) * 15), FEWS.flags, N]);
  const table = document.createElement("table");
  const head = document.createElement("tr");
  const headers = ["Flags", "Alert rate", ...SERIES.flatMap((s) => [`${s.label}: recall`, "precision"])];
  for (const h of headers) {
    const th = document.createElement("th");
    th.textContent = h;
    th.className = "n";
    head.append(th);
  }
  table.append(head);
  for (const kk of [...ks].sort((a, b) => a - b)) {
    const tr = document.createElement("tr");
    const cells = [String(kk), pct1(kk / N), ...SERIES.flatMap((s) => [pct1(CURVES[s.key][kk - 1].recall), pct1(CURVES[s.key][kk - 1].precision)])];
    for (const v of cells) {
      const td = document.createElement("td");
      td.textContent = v;
      td.className = "n";
      tr.append(td);
    }
    table.append(tr);
  }
  const cap = document.createElement("caption");
  cap.style.captionSide = "top";
  cap.style.textAlign = "left";
  cap.textContent = `Every 15 flags, plus ${FEWS.flags} (FEWS NET's number). FEWS NET's own projection: ${FEWS.flags} flags, recall ${pct1(FEWS.recall)}, precision ${pct1(FEWS.precision)}.`;
  table.prepend(cap);
  box.append(table);
}
$("tablebtn").addEventListener("click", () => {
  const box = $("table");
  box.hidden = !box.hidden;
  $("tablebtn").setAttribute("aria-pressed", String(!box.hidden));
  if (!box.hidden) renderTable();
});

$("source").textContent =
  `Each curve: one forecast's precision and recall at every number of flags over the ${N} at-risk county-rounds of the six test rounds, a tie at the cut split pro rata. ` +
  `FEWS NET's own projection flagged ${FEWS.flags} and is one point. "Redraw the six rounds" draws six rounds with replacement and recomputes everything, which is what the committed 90% intervals do 2,000 times; each redraw leaves the final model's curve and FEWS NET's point as ghosts. ` +
  `Models fixed before the test and scored once. Labels and projections: FEWS NET. Historical backtest, not a current forecast.`;

renderK();
// ?redraws=N starts the page with N redraws already drawn.
const startDraws = Math.min(200, Math.max(0, +params.get("redraws") || 0));
for (let i = 0; i < startDraws; i++) redraw();
