// Shared helpers for the visuals in docs/visuals/ (decisions D21, B17, D22). Each visual is a
// module that builds itself inside a container: mountMap, mountStrips, mountPR, mountCalibration.
// The standalone pages and the case study import them with a base path to data/.
import * as V from "./style/jp-viz.js";

export const SVG = "http://www.w3.org/2000/svg";
export const svgEl = (tag, attrs = {}) => {
  const n = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  return n;
};
export const svgText = (attrs, content) => {
  const t = svgEl("text", attrs);
  t.textContent = content;
  return t;
};
export const el = (tag, className, content) => {
  const n = document.createElement(tag);
  if (className) n.className = className;
  if (content !== undefined) n.textContent = content;
  return n;
};
export const button = (label, pressed = null) => {
  const b = el("button", null, label);
  b.type = "button";
  if (pressed !== null) b.setAttribute("aria-pressed", String(pressed));
  return b;
};
export const pct = (p) => `${Math.round(p * 100)}%`;
export const pct1 = (p) => `${(p * 100).toFixed(1)}%`;
export const count = (x) => (Math.abs(x - Math.round(x)) < 1e-9 ? String(Math.round(x)) : x.toFixed(1));
export const pts = (x) => `${x > 0 ? "+" : x < 0 ? "−" : ""}${Math.abs(x * 100).toFixed(1)}`;
export const params = new URLSearchParams(location.search);
let counter = 0;
export const uid = () => `viz${++counter}-${Math.random().toString(36).slice(2, 7)}`;

const cache = new Map();
export function load(url) {
  if (!cache.has(url)) {
    cache.set(
      url,
      fetch(url).then((r) => {
        if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
        return r.json();
      })
    );
  }
  return cache.get(url);
}

// mulberry32: a small seedable generator, so ?seed= makes a page's redraws repeatable.
export function makeRandom(seedValue) {
  let seed = seedValue >>> 0;
  return () => {
    seed = (seed + 0x6d2b79f5) >>> 0;
    let t = seed;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function quantile(arr, q) {
  const a = [...arr].sort((p, q2) => p - q2);
  const pos = (a.length - 1) * q;
  const lo = Math.floor(pos);
  const hi = Math.ceil(pos);
  return a[lo] + (a[hi] - a[lo]) * (pos - lo);
}

// Precision and recall at every number of flags k, as in src/ssd_ews/metrics.py: the rows are
// ranked by score and a tie at the cut is split pro rata. out[k - 1] is the point at k flags.
export function prCurve(rows, key) {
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
  return out;
}
export function fewsnetPoint(rows) {
  const flags = rows.reduce((a, r) => a + r.f, 0);
  const hits = rows.reduce((a, r) => a + r.f * r.y, 0);
  const events = rows.reduce((a, r) => a + r.y, 0);
  return { flags, hits, events, recall: hits / events, precision: hits / flags };
}

// The test rows behind the chart, the strips and the calibration strip, parsed once per base path.
const parsed = new Map();
export function testRows(base) {
  if (!parsed.has(base)) {
    parsed.set(
      base,
      load(base + "data/rows.json").then((data) => {
        const col = Object.fromEntries(data.columns.map((c, i) => [c, i]));
        const ROWS = data.rows.map((r) => ({
          round: r[col.round],
          county: col.county === undefined ? -1 : r[col.county],
          y: r[col.y],
          h: r[col.h],
          c: r[col.c],
          s: r[col.s],
          f: r[col.fewsnet_flag],
        }));
        const byRound = data.rounds.map((_, i) => ROWS.filter((r) => r.round === i));
        const SERIES = [
          { key: "h", label: data.series.h, short: "Final model", color: V.cat[0] },
          { key: "c", label: data.series.c, short: "Open-data model", color: V.cat[1] },
          { key: "s", label: data.series.s, short: "Seasonal rate", color: V.cat[2] },
        ];
        const N = ROWS.length;
        const EVENTS = ROWS.reduce((a, r) => a + r.y, 0);
        const CURVES = Object.fromEntries(SERIES.map((s) => [s.key, prCurve(ROWS, s.key)]));
        const FEWS = fewsnetPoint(ROWS);
        return {
          meta: data.meta,
          rounds: data.rounds,
          counties: data.counties || [],
          ROWS,
          byRound,
          SERIES,
          N,
          EVENTS,
          RATE: EVENTS / N,
          CURVES,
          FEWS,
        };
      })
    );
  }
  return parsed.get(base);
}

// A plain table: headers, rows of strings, the indices of numeric columns (right-aligned).
export function buildTable({ caption, headers, rows, numeric = [] }) {
  const table = el("table");
  if (caption) {
    const cap = el("caption", null, caption);
    cap.style.captionSide = "top";
    cap.style.textAlign = "left";
    table.append(cap);
  }
  const head = el("tr");
  headers.forEach((h, i) => head.append(el("th", numeric.includes(i) ? "n" : "", h)));
  table.append(head);
  for (const r of rows) {
    const tr = el("tr");
    r.forEach((v, i) => tr.append(el("td", numeric.includes(i) ? "n" : "", v)));
    table.append(tr);
  }
  return table;
}

// A button that shows and hides a box, rendering it on first show.
export function toggle(btn, box, render) {
  btn.setAttribute("aria-pressed", "false");
  if (!box.id) box.id = uid();
  btn.setAttribute("aria-controls", box.id);
  btn.addEventListener("click", () => {
    box.hidden = !box.hidden;
    btn.setAttribute("aria-pressed", String(!box.hidden));
    if (!box.hidden) render();
  });
}
