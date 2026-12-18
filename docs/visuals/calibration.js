// The calibration strip (overnight brief of 18 December 2026, item 2): the 303 test rows sorted
// by the final model's forecast and split into fifths. Each fifth is a row of dots, one per
// county-round, filled where the county entered phase 4+, beside the fifth's mean forecast and
// what happened. mountCalibration(root, opts) returns {groups}.
import * as V from "./style/jp-viz.js";
import { el, button, pct, testRows, buildTable, toggle } from "./common.js";

const PITCH = 12; // a 10 px dot and a 2 px gap, as pages.css draws them

export async function mountCalibration(root, opts = {}) {
  const o = { base: "./", headline: null, legend: true, table: true, source: true, ...opts };
  const T = await testRows(o.base);
  const { ROWS, N, rounds, counties } = T;
  root.classList.add("jpv", "viz-cal");

  const sorted = [...ROWS].sort((a, b) => a.h - b.h || a.round - b.round);
  const groups = [];
  for (let i = 0; i < 5; i++) {
    const rows = sorted.slice(Math.round((i * N) / 5), Math.round(((i + 1) * N) / 5));
    const entries = rows.reduce((a, r) => a + r.y, 0);
    groups.push({
      rows,
      n: rows.length,
      entries,
      mean: rows.reduce((a, r) => a + r.h, 0) / rows.length,
      obs: entries / rows.length,
      lo: rows[0].h,
      hi: rows[rows.length - 1].h,
    });
  }
  groups.reverse(); // the highest forecasts first
  const top = groups[0];
  if (o.headline) o.headline.textContent = `When it said ${pct(top.mean)}, about ${pct(top.obs)} happened.`;

  // --- the five rows ---------------------------------------------------------------------------
  const box = el("div", "cal-rows");
  const tip = V.tooltip(box);
  for (const g of groups) {
    const row = el("div", "cal-row");
    const said = el("div", "cal-said");
    said.append(el("b", null, `Said ${pct(g.mean)}`), el("small", null, `forecasts from ${pct(g.lo)} to ${pct(g.hi)}`));
    const dots = el("div", "cal-dots");
    dots.setAttribute("role", "img");
    dots.setAttribute("aria-label", `${g.n} county-rounds with a mean forecast of ${pct(g.mean)}: ${g.entries} entered phase 4+, ${pct(g.obs)}`);
    const ordered = [...g.rows].sort((a, b) => b.y - a.y || b.h - a.h); // entries first, so the row reads as a share
    for (const r of ordered) {
      const d = el("i", r.y ? "on" : "");
      d.dataset.county = String(r.county);
      d.dataset.round = String(r.round);
      d.dataset.h = String(r.h);
      d.dataset.y = String(r.y);
      dots.append(d);
    }
    const mark = el("b", "mark");
    mark.setAttribute("aria-hidden", "true");
    dots.append(mark);
    const happened = el("div", "cal-happened");
    happened.append(el("b", null, `${pct(g.obs)} happened`), el("small", null, `${g.entries} of ${g.n} entered phase 4+`));
    row.append(said, dots, happened);
    box.append(row);
    g.dots = dots;
    g.mark = mark;
  }
  root.append(box);

  // The bar marks the mean forecast: where the filled dots would end if the forecasts were exactly
  // right. When a fifth's dots wrap onto several lines, it sits on the line that position falls on.
  function placeMarks() {
    for (const g of groups) {
      const dots = [...g.dots.querySelectorAll("i")];
      const top0 = dots[0].offsetTop;
      const perLine = Math.max(1, dots.filter((d) => d.offsetTop === top0).length);
      const at = g.mean * g.n;
      const line = Math.min(Math.floor(at / perLine), Math.ceil(dots.length / perLine) - 1);
      g.mark.style.left = `${Math.round((at - line * perLine) * PITCH)}px`;
      g.mark.style.top = `${dots[line * perLine].offsetTop - 2}px`;
    }
  }
  new ResizeObserver(placeMarks).observe(box);
  placeMarks();

  // Hover: which county-round a dot is.
  box.addEventListener("pointerover", (e) => {
    const d = e.target.closest("i");
    if (!d || !box.contains(d)) return;
    const b = box.getBoundingClientRect();
    const r = d.getBoundingClientRect();
    tip.show(r.left - b.left + 5, r.top - b.top, [
      { strong: counties[+d.dataset.county] ?? "County" },
      { name: `${V.monthLong(rounds[+d.dataset.round])} round` },
      `Forecast ${pct(+d.dataset.h)}`,
      d.dataset.y === "1" ? "Entered phase 4+ at the next round" : "Did not enter phase 4+",
    ]);
  });
  box.addEventListener("pointerout", (e) => {
    if (!e.relatedTarget || !box.contains(e.relatedTarget) || !e.relatedTarget.closest("i")) tip.hide();
  });

  // --- legend, table, source -------------------------------------------------------------------
  if (o.legend) {
    const legend = el("div", "legendrow");
    const key = (cls, label) => {
      const k = el("span", "viz-key");
      k.append(el("i", `cal-key ${cls}`), el("span", null, label));
      return k;
    };
    legend.append(key("on", "entered phase 4+ at the next round"), key("", "did not"), key("mark", "the fifth's mean forecast"));
    root.append(legend);
  }
  if (o.table) {
    const controls = el("div", "controls");
    const tableBtn = button("Table", false);
    controls.append(tableBtn);
    const tableBox = el("div", "tablewrap");
    tableBox.hidden = true;
    root.append(controls, tableBox);
    toggle(tableBtn, tableBox, () => {
      tableBox.replaceChildren(
        buildTable({
          caption: `The ${N} at-risk county-rounds of the six test rounds in fifths of the final model's forecast`,
          headers: ["Fifth", "Forecasts", "County-rounds", "Mean forecast", "Entered phase 4+", "Share that entered"],
          rows: groups.map((g, i) => [["Highest", "Second", "Third", "Fourth", "Lowest"][i], `${pct(g.lo)} to ${pct(g.hi)}`, String(g.n), pct(g.mean), String(g.entries), pct(g.obs)]),
          numeric: [2, 3, 4, 5],
        })
      );
    });
  }
  if (o.source) {
    root.append(
      el(
        "p",
        "source",
        `The ${N} at-risk county-rounds of the six test rounds, February 2023 to October 2024, sorted by the final model's forecast and split into fifths; each dot is one county-round, filled if the county was in phase 4+ at the next round. ` +
          `Model fixed before the test and scored once. Classifications: FEWS NET. Historical backtest, not a current forecast.`
      )
    );
  }
  return { groups: groups.map(({ n, entries, mean, obs, lo, hi }) => ({ n, entries, mean, obs, lo, hi })) };
}
