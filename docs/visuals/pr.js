// Precision against recall on the test rows, with a draggable alert budget and a live bootstrap
// over the six rounds (decisions D21, B17, D22). Data: data/rows.json, from the test run's outputs.
// mountPR(root, opts) builds the chart inside root and returns {setK, redraw, clear, k, onChange, T}.
import * as V from "./style/jp-viz.js";
import { svgEl, svgText, el, button, pct, pct1, count, pts, testRows, prCurve, fewsnetPoint, makeRandom, quantile, buildTable, toggle } from "./common.js";

const diamond = (cx, cy, size) => `M${cx},${cy - size}L${cx + size},${cy}L${cx},${cy + size}L${cx - size},${cy}Z`;

export async function mountPR(root, opts = {}) {
  const o = { base: "./", slider: true, k: null, redraws: 0, seed: null, legend: true, counts: true, redrawControls: true, table: true, source: true, ...opts };
  const T = await testRows(o.base);
  const { byRound, SERIES, N, EVENTS, RATE, CURVES, FEWS, rounds, meta } = T;
  const reduced = V.reducedMotion();
  const random = makeRandom(o.seed === null || o.seed === undefined ? Date.now() : +o.seed);
  let k = o.k ?? FEWS.flags;
  const draws = []; // the redraws so far: {picks, curves, fews, model, diff}
  const listeners = [];
  root.classList.add("jpv", "viz-pr");

  // --- the pieces, in reading order --------------------------------------------------------
  let range = null;
  let out = null;
  if (o.slider) {
    const controls = el("div", "controls");
    const label = el("label", null, "Counties flagged ");
    range = el("input");
    range.type = "range";
    range.min = "1";
    range.max = String(N);
    range.step = "1";
    range.value = String(k);
    label.append(range);
    out = el("output", "readout");
    const fewsBtn = button("FEWS NET's number");
    controls.append(label, out, fewsBtn);
    root.append(controls);
    range.addEventListener("input", () => setK(+range.value));
    fewsBtn.addEventListener("click", () => setK(FEWS.flags));
  }
  if (o.legend) {
    const legend = el("div", "legendrow");
    for (const s of SERIES) {
      const key = el("span", "viz-key");
      const line = el("i", "key-line");
      line.style.background = s.color;
      key.append(line, el("span", null, s.label));
      legend.append(key);
    }
    const fk = el("span", "viz-key");
    fk.append(el("i", "key-diamond"), el("span", null, `FEWS NET's own projection (${FEWS.flags} flags)`));
    legend.append(fk);
    root.append(legend);
  }
  const figwrap = el("div", "figwrap");
  const svg = svgEl("svg", { class: "chart", role: "img" });
  const svgTitle = svgEl("title");
  svgTitle.textContent = "Precision against recall on the six test rounds";
  svg.append(svgTitle);
  figwrap.append(svg);
  root.append(figwrap);
  const tip = V.tooltip(figwrap);
  const atk = el("div", "tablewrap");
  if (o.counts) root.append(atk);
  const redrawRow = el("div", "controls");
  const redrawBtn = button("Redraw the six rounds");
  const redraw25 = button("Redraw 25 times");
  const clearBtn = button("Clear");
  const tableBtn = button("Table", false);
  redrawRow.append(redrawBtn, redraw25, clearBtn);
  if (o.table) redrawRow.append(tableBtn);
  const chips = el("div", "chips");
  const boot = el("p", "readout");
  if (o.redrawControls) root.append(redrawRow, chips, boot);
  const tableBox = el("div", "tablewrap");
  tableBox.hidden = true;
  if (o.table) root.append(tableBox);
  const source = el("p", "source");
  if (o.source) root.append(source);

  // --- the chart: drawn for the width it has, again when that crosses the narrow line --------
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

    svg.replaceChildren(svgTitle);
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    const gGrid = svgEl("g");
    const gGhost = svgEl("g", { "aria-hidden": "true" });
    const gLines = svgEl("g");
    const gMarks = svgEl("g");
    const gHover = svgEl("g", { "aria-hidden": "true" });
    svg.append(gGrid, gGhost, gLines, gMarks, gHover);

    for (let v = 0; v <= 1 + 1e-9; v += step) {
      gGrid.append(svgEl("line", { x1: x(v), x2: x(v), y1: y(0), y2: y(top), stroke: "var(--viz-grid)", "stroke-width": 1 }));
      gGrid.append(svgText({ x: x(v), y: y(0) + 16, "text-anchor": "middle", fill: "var(--viz-ink-2)", "font-size": fs }, pct(v)));
    }
    for (let v = 0; v <= top + 1e-9; v += step) {
      gGrid.append(svgEl("line", { x1: x(0), x2: x(1), y1: y(v), y2: y(v), stroke: "var(--viz-grid)", "stroke-width": 1 }));
      gGrid.append(svgText({ x: x(0) - 7, y: y(v) + 4, "text-anchor": "end", fill: "var(--viz-ink-2)", "font-size": fs }, pct(v)));
    }
    gGrid.append(svgEl("line", { x1: x(0), x2: x(1), y1: y(0), y2: y(0), stroke: "var(--viz-axis)", "stroke-width": 1 }));
    gGrid.append(svgEl("line", { x1: x(0), x2: x(0), y1: y(0), y2: y(top), stroke: "var(--viz-axis)", "stroke-width": 1 }));
    gGrid.append(
      svgText(
        { x: x(0.5), y: H - 8, "text-anchor": "middle", fill: "var(--viz-ink)", "font-size": fs + 1 },
        narrow ? `Recall: share of the ${EVENTS} entries flagged` : `Recall: share of the ${EVENTS} entries that were flagged`
      )
    );
    const ylx = narrow ? 12 : 14;
    gGrid.append(
      svgText(
        { x: ylx, y: y(top / 2), "text-anchor": "middle", fill: "var(--viz-ink)", "font-size": fs + 1, transform: `rotate(-90 ${ylx} ${y(top / 2)})` },
        narrow ? "Precision: share of flags right" : "Precision: share of flags that were right"
      )
    );
    // No skill: flags given at random are right at the event rate.
    gGrid.append(svgEl("line", { x1: x(0), x2: x(1), y1: y(RATE), y2: y(RATE), stroke: "var(--viz-ink-2)", "stroke-width": 1.5, "stroke-dasharray": "6 4" }));
    gGrid.append(
      svgText({ x: x(1) - 4, y: y(RATE) + fs + 3, "text-anchor": "end", fill: "var(--viz-ink-2)", "font-size": fs }, narrow ? `no skill, ${pct(RATE)}` : `no skill: the event rate, ${pct(RATE)}`)
    );
    for (const s of SERIES) {
      gLines.append(svgEl("path", { d: pathD(CURVES[s.key]), fill: "none", stroke: s.color, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }));
    }
    // FEWS NET's own projection: one point.
    gMarks.append(svgEl("path", { d: diamond(x(FEWS.recall), y(FEWS.precision), 7), fill: "var(--viz-ink)", stroke: "var(--viz-surface)", "stroke-width": 2 }));
    gMarks.append(svgText({ x: x(FEWS.recall) + 11, y: y(FEWS.precision) - 9, fill: "var(--viz-ink)", "font-size": fs + 0.5, "font-weight": 600 }, `FEWS NET: ${pct(FEWS.recall)}`));
    // The sliding dots and their labels.
    const dots = {};
    for (const s of SERIES) {
      const dot = svgEl("circle", { r: 6, fill: s.color, stroke: "var(--viz-surface)", "stroke-width": 2 });
      const lab = svgText({ fill: "var(--viz-ink)", "font-size": fs + 0.5, "font-weight": 600, "text-anchor": "middle" }, "");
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
  function renderK() {
    if (out) out.textContent = `${k} of ${N} (${pct1(k / N)})${k === FEWS.flags ? ": as many as FEWS NET flagged" : ""}`;
    if (range && +range.value !== k) range.value = String(k);
    placeDots();
    if (o.counts) {
      const rows = [
        ...SERIES.map((s) => {
          const p = CURVES[s.key][k - 1];
          return [s.short, String(k), `${count(p.hits)} of ${EVENTS}`, pct1(p.recall), count(k - p.hits), pct1(p.precision)];
        }),
        ["FEWS NET's own projection", String(FEWS.flags), `${FEWS.hits} of ${EVENTS}`, pct1(FEWS.recall), count(FEWS.flags - FEWS.hits), pct1(FEWS.precision)],
      ];
      atk.replaceChildren(buildTable({ headers: ["Forecast", "Flags", "Entries caught", "Recall", "False alarms", "Precision"], rows, numeric: [1, 2, 3, 4, 5] }));
    }
  }
  function setK(nk, { silent = false } = {}) {
    k = Math.min(N, Math.max(1, Math.round(nk)));
    renderK();
    if (!silent) for (const cb of listeners) cb(k);
  }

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

  // --- the live bootstrap: redraw the six rounds ----------------------------------------------
  function redraw() {
    const picks = Array.from({ length: rounds.length }, () => Math.floor(random() * rounds.length));
    const rows = picks.flatMap((i) => byRound[i]);
    const curves = { h: prCurve(rows, "h") };
    const fews = fewsnetPoint(rows);
    const model = curves.h[fews.flags - 1];
    const d = { picks, curves, fews, model, diff: model.recall - fews.recall };
    draws.push(d);
    drawGhost(d, true);
    chips.replaceChildren();
    const counts = new Map();
    for (const i of picks) counts.set(i, (counts.get(i) || 0) + 1);
    for (const [i, c] of [...counts].sort((a, b) => a[0] - b[0])) chips.append(el("span", "chip", `${V.monthShort(rounds[i])}${c > 1 ? ` ×${c}` : ""}`));
    renderBoot();
  }
  function renderBoot() {
    boot.replaceChildren();
    if (!draws.length) return;
    const last = draws[draws.length - 1];
    const diffs = draws.map((d) => d.diff);
    const c = meta.committed["lr_history|recall_minus_ml2"];
    boot.append(
      el("span", null, `This redraw: FEWS NET flagged ${last.fews.flags} and caught ${pct(last.fews.recall)}; the final model, flagging ${last.fews.flags}, caught ${pct(last.model.recall)}: ${pts(last.diff)} points. `)
    );
    if (draws.length >= 10) {
      boot.append(el("b", null, `Over ${draws.length} redraws the difference ran from ${pts(quantile(diffs, 0.05))} to ${pts(quantile(diffs, 0.95))} points (middle 90%). `));
    } else {
      boot.append(el("span", null, `${draws.length} redraw${draws.length > 1 ? "s" : ""} so far: ${diffs.map(pts).join(", ")}. `));
    }
    boot.append(el("span", null, `On the six rounds as they happened: ${pts(c.estimate)} points, and from 2,000 resamples ${pts(c.low)} to ${pts(c.high)}.`));
  }
  function clear() {
    draws.length = 0;
    G.gGhost.replaceChildren();
    chips.replaceChildren();
    renderBoot();
  }
  redrawBtn.addEventListener("click", redraw);
  redraw25.addEventListener("click", () => {
    for (let i = 0; i < 25; i++) redraw();
  });
  clearBtn.addEventListener("click", clear);

  // --- table view: recall and precision along each curve --------------------------------------
  function renderTable() {
    const ks = new Set([...Array.from({ length: Math.floor(N / 15) }, (_, i) => (i + 1) * 15), FEWS.flags, N]);
    const rows = [...ks].sort((a, b) => a - b).map((kk) => [String(kk), pct1(kk / N), ...SERIES.flatMap((s) => [pct1(CURVES[s.key][kk - 1].recall), pct1(CURVES[s.key][kk - 1].precision)])]);
    const headers = ["Flags", "Alert rate", ...SERIES.flatMap((s) => [`${s.short}: recall`, "precision"])];
    tableBox.replaceChildren(
      buildTable({
        caption: `Every 15 flags, plus ${FEWS.flags} (FEWS NET's number). FEWS NET's own projection: ${FEWS.flags} flags, recall ${pct1(FEWS.recall)}, precision ${pct1(FEWS.precision)}.`,
        headers,
        rows,
        numeric: headers.map((_, i) => i),
      })
    );
  }
  toggle(tableBtn, tableBox, renderTable);

  source.textContent =
    `Each curve: one forecast's precision and recall at every number of flags over the ${N} at-risk county-rounds of the six test rounds, a tie at the cut split pro rata. ` +
    `FEWS NET's own projection flagged ${FEWS.flags} and is one point. "Redraw the six rounds" draws six rounds with replacement and recomputes everything, which is what the committed 90% intervals do 2,000 times; each redraw leaves the final model's curve and FEWS NET's point as ghosts. ` +
    `Models fixed before the test and scored once. Labels and projections: FEWS NET. Historical backtest, not a current forecast.`;

  renderK();
  for (let i = 0; i < Math.min(200, Math.max(0, o.redraws || 0)); i++) redraw();
  return {
    setK,
    redraw,
    clear,
    get k() {
      return k;
    },
    onChange: (cb) => listeners.push(cb),
    T,
  };
}
