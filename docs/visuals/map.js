// The county map that plays through the six test rounds (decisions D21, B17, D22). Everything
// shown is read from data/map.json, which scripts/build_visual_data.py writes from the test run's
// outputs: a historical backtest, never a current forecast (D5). mountMap(root, opts) builds the
// map inside root and returns {show, play, stop, rounds, current, onChange}.
import * as V from "./style/jp-viz.js";
import { svgEl, el, button, pct, count, load, uid, buildTable, toggle } from "./common.js";

const longDate = (iso) => {
  if (!iso) return "";
  const [y, m, d] = iso.split("-");
  return `${+d} ${V.monthName(`${y}-${m}`)} ${y}`;
};

export async function mountMap(root, opts = {}) {
  const o = { base: "./", round: null, controls: true, stat: true, legend: true, source: true, caveat: true, ...opts };
  const { meta, rounds, counties } = await load(o.base + "data/map.json");
  const id = uid();
  const reduced = V.reducedMotion();
  root.classList.add("jpv", "viz-map");

  // Classes of the forecast: the flag cut is one of the breaks, so "flagged" reads off the fill.
  const cut = meta.cut;
  const breaks = cut > 0.21 && cut < 0.42 ? [0.1, 0.2, cut, 0.45] : [0.1, 0.2, 0.3, 0.45];
  const colors = V.steps(V.ramps.water, breaks.length + 1);
  const fillFor = (p) => colors[V.classify(p, breaks)];

  // --- the pieces, in reading order --------------------------------------------------------
  const controls = el("div", "controls");
  const playBtn = button("Play", false);
  const scrubLabel = el("label", null, "Round ");
  const scrub = el("input");
  scrub.type = "range";
  scrub.min = "0";
  scrub.max = String(rounds.length - 1);
  scrub.step = "1";
  scrub.value = "0";
  scrubLabel.append(scrub);
  const roundsBox = el("div", "rounds");
  roundsBox.setAttribute("role", "group");
  roundsBox.setAttribute("aria-label", "Test rounds");
  const tableBtn = button("Table", false);
  controls.append(playBtn, scrubLabel, roundsBox, tableBtn);
  const stat = el("p", "stat");
  const figwrap = el("div", "figwrap");
  const svg = svgEl("svg", { class: "map", role: "img", viewBox: meta.viewbox.join(" "), "aria-labelledby": `${id}-title` });
  const svgTitle = svgEl("title", { id: `${id}-title` });
  svg.append(svgTitle);
  const badge = el("span", "tag backtest badge", "Historical backtest");
  const cav = el("div", "caveat");
  cav.hidden = true;
  figwrap.append(svg, badge, cav);
  const legendBox = el("div");
  const tableBox = el("div", "tablewrap");
  tableBox.hidden = true;
  const source = el("p", "source");
  if (o.controls) root.append(controls);
  if (o.stat) root.append(stat);
  root.append(figwrap);
  if (o.legend) root.append(legendBox);
  if (o.controls) root.append(tableBox);
  if (o.source) root.append(source);

  // --- the SVG: patterns, fills, hatching, dots -------------------------------------------
  const defs = svgEl("defs");
  // Two-tone hatch (an ink line beside a surface line) reads on the lightest and darkest fill.
  const hatch = svgEl("pattern", { id: `${id}-hatch`, patternUnits: "userSpaceOnUse", width: 9, height: 9, patternTransform: "rotate(45)" });
  hatch.append(svgEl("line", { x1: 1, y1: 0, x2: 1, y2: 9, stroke: "var(--viz-ink)", "stroke-width": 1.6, opacity: 0.7 }));
  hatch.append(svgEl("line", { x1: 2.8, y1: 0, x2: 2.8, y2: 9, stroke: "var(--viz-surface)", "stroke-width": 1.4, opacity: 0.8 }));
  // Counties already in phase 4+ are not at risk: a neutral fill with a fine dot pattern (D22).
  const off = svgEl("pattern", { id: `${id}-off`, patternUnits: "userSpaceOnUse", width: 7, height: 7 });
  off.append(svgEl("rect", { width: 7, height: 7, fill: "var(--map-off)" }));
  const offDot = svgEl("circle", { cx: 3.5, cy: 3.5, r: 1.1, fill: "var(--map-off-dot)" });
  offDot.style.opacity = "var(--map-off-dot-opacity)";
  off.append(offDot);
  defs.append(hatch, off);
  const gFill = svgEl("g");
  const gHatch = svgEl("g");
  const gDots = svgEl("g");
  svg.append(defs, gFill, gHatch, gDots);

  const byCode = new Map();
  for (const c of counties) {
    const path = svgEl("path", { d: c.d, class: "county", tabindex: 0, role: "img" });
    const h = svgEl("path", { d: c.d, class: "hatch", fill: `url(#${id}-hatch)`, opacity: 0 });
    const dot = svgEl("circle", { class: "dot", cx: c.cx, cy: c.cy, r: 6, display: "none" });
    gFill.append(path);
    gHatch.append(h);
    gDots.append(dot);
    byCode.set(c.code, { ...c, path, hatch: h, dot });
  }
  // The map keeps its aspect ratio inside whatever box it gets, so the drawn scale is the smaller ratio.
  const drawnScale = () => {
    const r = svg.getBoundingClientRect();
    return Math.min(r.width / meta.viewbox[2], r.height / meta.viewbox[3]) || 1;
  };
  function sizeDots() {
    const scale = drawnScale();
    for (const c of byCode.values()) {
      c.dot.setAttribute("r", (4.6 / scale).toFixed(2));
      c.dot.setAttribute("stroke-width", (2 / scale).toFixed(2));
    }
  }
  new ResizeObserver(sizeDots).observe(svg);

  const tip = V.tooltip(figwrap);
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

  // --- rounds ------------------------------------------------------------------------------
  let current = 0;
  let timer = null;
  const listeners = [];
  rounds.forEach((r, i) => {
    const b = button(V.monthShort(r.round), false);
    b.addEventListener("click", () => {
      stop();
      show(i);
    });
    roundsBox.append(b);
  });

  function show(i) {
    current = i;
    const R = rounds[i];
    scrub.value = String(i);
    [...roundsBox.children].forEach((b, j) => b.setAttribute("aria-pressed", String(j === i)));
    for (const c of byCode.values()) {
      const row = R.counties[c.code];
      c.path.style.fill = row ? fillFor(row.p) : `url(#${id}-off)`;
      c.hatch.style.opacity = row && row.ml2 >= 4 ? 1 : 0;
      c.dot.setAttribute("display", row && row.y ? "inline" : "none");
      const lines = describe(c, row);
      c.path.setAttribute("aria-label", lines.map((l) => l.strong ?? l.name ?? l).join(". "));
      c.path.onpointermove = (e) => {
        const b = figwrap.getBoundingClientRect();
        tip.show(e.clientX - b.left, e.clientY - b.top, lines);
      };
      c.path.onpointerleave = () => tip.hide();
      c.path.onfocus = () => {
        const scale = drawnScale();
        tip.show(c.cx * scale, c.cy * scale, lines);
      };
      c.path.onblur = () => tip.hide();
    }
    svgTitle.textContent = `${V.monthLong(R.round)} round: the model's forecast, FEWS NET's projection and the counties that entered phase 4+`;
    stat.replaceChildren(
      el("b", null, `${V.monthLong(R.round)} round`),
      el("span", null, `, forecast made at the ${V.monthLong(R.forecast_round)} round and issued by the end of ${V.monthLong(R.issue_month)} · ${R.at_risk} at-risk counties, `),
      el("b", null, `${R.entries} entered phase 4+`),
      el("span", null, ` · model flagged ${count(R.model_flags)}, caught ${count(R.model_hits)} · FEWS NET flagged ${R.fewsnet_flags}, caught ${R.fewsnet_hits}`)
    );
    if (o.caveat && R.outlook === "late") {
      cav.hidden = false;
      cav.replaceChildren(
        el("span", "tag", "Timing caveat"),
        el("div", null, `FEWS NET's ${V.monthLong(R.forecast_round)} Outlook came out on ${longDate(R.outlook_published)}, after the issue date (end of ${V.monthLong(R.issue_month)}): neither this forecast nor FEWS NET's projection could have been issued on time.`)
      );
    } else {
      cav.hidden = true;
    }
    if (!tableBox.hidden) renderTable();
    for (const cb of listeners) cb(R.round, i);
  }
  scrub.addEventListener("input", () => {
    stop();
    show(+scrub.value);
  });

  // Play: one round every 2.4 s, started by the reader, never on its own.
  function stop() {
    if (timer) clearInterval(timer);
    timer = null;
    playBtn.setAttribute("aria-pressed", "false");
    playBtn.textContent = "Play";
  }
  function play() {
    if (timer) return;
    playBtn.setAttribute("aria-pressed", "true");
    playBtn.textContent = "Pause";
    timer = setInterval(() => show((current + 1) % rounds.length), reduced ? 3200 : 2400);
  }
  playBtn.addEventListener("click", () => (timer ? stop() : play()));

  // --- legend ------------------------------------------------------------------------------
  const legend = V.legend({
    title: "The model's forecast: chance of entering phase 4+ at the next round",
    colors,
    ticks: breaks.map((b) => pct(b)),
    keys: [{ shape: "dot", color: "var(--viz-ink)", label: "entered phase 4+ at the next round" }],
  });
  const swatchKey = (fill, label) => {
    const key = el("span", "viz-key");
    const sw = svgEl("svg", { width: 14, height: 14, "aria-hidden": "true" });
    sw.append(svgEl("rect", { width: 14, height: 14, rx: 2, fill: "var(--viz-nodata)", stroke: "var(--viz-border)" }));
    sw.append(svgEl("rect", { width: 14, height: 14, rx: 2, fill }));
    key.append(sw, el("span", null, label));
    return key;
  };
  legend.insertBefore(swatchKey(`url(#${id}-off)`, "already in phase 4+ at the forecast round, not at risk"), legend.querySelector(".viz-key"));
  legend.append(swatchKey(`url(#${id}-hatch)`, "FEWS NET projected phase 4+"));
  legend.append(el("span", null, `The model flags ${pct(cut)} and above: the ${meta.flags} highest of its ${meta.rows} test scores, as many as FEWS NET flagged.`));
  legendBox.append(legend);

  // --- table view ----------------------------------------------------------------------------
  function renderTable() {
    const R = rounds[current];
    const rows = Object.entries(R.counties)
      .map(([code, row]) => ({ c: byCode.get(code), row }))
      .sort((a, b) => b.row.p - a.row.p)
      .map(({ c, row }) => [c.name, c.state, pct(row.p), row.flag ? "flagged" : "", String(row.ml2) + (row.ml2 >= 4 ? " (flagged)" : ""), row.y ? "yes" : "no"]);
    tableBox.replaceChildren(
      buildTable({
        caption: `${V.monthLong(R.round)} round: the ${R.at_risk} at-risk counties, highest forecast first`,
        headers: ["County", "State", "Model forecast", "Model flag", "FEWS NET projected phase", "Entered phase 4+"],
        rows,
        numeric: [2],
      }),
      el("p", "stat", `Already in phase 4+ at the forecast round, not at risk (${R.phase4_already.length}): ${R.phase4_already.map((code) => byCode.get(code).name).join(", ")}.`)
    );
  }
  toggle(tableBtn, tableBox, renderTable);

  // --- source line ----------------------------------------------------------------------------
  source.textContent =
    `Model: logistic regression on open data (rainfall, vegetation, conflict, prices) plus FEWS NET's own history of the county, fixed before the test and scored once. ` +
    `Both flag ${meta.flags} of the ${meta.rows} test rows, FEWS NET's number: the model caught ${count(meta.model_hits)} of the ${meta.entries} entries, FEWS NET's projection ${meta.fewsnet_hits}. ` +
    `Classifications and projections: FEWS NET. Boundaries: COD-AB (OCHA); names and boundaries do not imply official endorsement by the United Nations, and Abyei's final status is not determined. ` +
    `Historical backtest of forecasts for February 2023 to October 2024, not a current forecast.`;

  // --- start ----------------------------------------------------------------------------------
  const start = Math.max(0, rounds.findIndex((r) => r.round === o.round));
  sizeDots();
  show(start);
  requestAnimationFrame(() => svg.classList.add("live")); // the first frame paints at once; later rounds fade

  return {
    show(r) {
      const i = typeof r === "number" ? r : rounds.findIndex((x) => x.round === r);
      if (i >= 0 && i < rounds.length) show(i);
    },
    play,
    stop,
    rounds: rounds.map((r) => r.round),
    get current() {
      return rounds[current].round;
    },
    onChange: (cb) => listeners.push(cb),
  };
}
