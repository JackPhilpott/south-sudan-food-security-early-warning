// jp-viz: house style helpers for charts and maps on jackphilpott.github.io.
// Plain ES module, no dependencies. Colours are CSS custom properties defined in
// jp-viz.css (light and dark), so marks written with var(--viz-...) follow the
// site's light/dark toggle without a redraw. See styles/viz/README.md.

export const v = (name) => `var(--viz-${name})`;

// Colour roles. Categorical slots are used in this order and never cycled.
export const cat = [1, 2, 3, 4, 5, 6].map((i) => v(`cat-${i}`));
export const highlight = v("highlight");
export const ramps = {
  water: [1, 2, 3, 4, 5, 6, 7].map((i) => v(`water-${i}`)), // sequential
  rain: [1, 2, 3, 4, 5, 6, 7].map((i) => v(`rain-${i}`)), // diverging, 4 = neutral
  veg: [1, 2, 3, 4, 5, 6, 7].map((i) => v(`veg-${i}`)), // diverging, 4 = neutral
};
export const ink = v("ink");
export const ink2 = v("ink-2");
export const grid = v("grid");
export const axis = v("axis");
export const surface = v("surface");
export const faded = v("faded");
export const nodata = v("nodata");

// Pick n steps of a 7-step ramp, spread from end to end.
export function steps(ramp, n) {
  if (n >= ramp.length) return ramp.slice();
  return Array.from({ length: n }, (_, i) => ramp[Math.round((i * (ramp.length - 1)) / (n - 1))]);
}

// Class index of a value for ascending breaks [b1, b2, ...]: below b1 -> 0, ... ; null -> -1.
export function classify(value, breaks) {
  if (value === null || value === undefined || Number.isNaN(value)) return -1;
  let i = 0;
  while (i < breaks.length && value >= breaks[i]) i++;
  return i;
}

// Formats (British English, thin numbers)
const nf0 = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 0 });
const nf1 = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 1, minimumFractionDigits: 1 });
const nf2 = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 2, minimumFractionDigits: 2 });
export const fmt = {
  int: (x) => nf0.format(x),
  one: (x) => nf1.format(x),
  two: (x) => nf2.format(x),
  km2: (x) => (x < 10 ? nf1.format(x) : nf0.format(x)) + " km²",
  pct: (x) => (x < 1 ? nf2.format(x) : nf1.format(x)) + "%",
  signed: (x) => (x > 0 ? "+" : x < 0 ? "−" : "") + nf1.format(Math.abs(x)),
};
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
export const monthLong = (ym) => `${MONTHS[+ym.slice(5, 7) - 1]} ${ym.slice(0, 4)}`;
export const monthShort = (ym) => `${MONTHS[+ym.slice(5, 7) - 1].slice(0, 3)} ${ym.slice(0, 4)}`;
export const monthName = (ym) => MONTHS[+ym.slice(5, 7) - 1];

// Environment
export const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
export const isDark = () => document.body.classList.contains("quarto-dark");
export function onThemeChange(callback) {
  const mo = new MutationObserver(() => callback(isDark()));
  mo.observe(document.body, { attributes: true, attributeFilter: ["class"] });
  return () => mo.disconnect();
}

// Small DOM helpers (text always goes in with textContent)
export function el(tag, attrs = {}, ...children) {
  const svgTags = new Set(["svg", "g", "path", "circle", "line", "text", "tspan", "rect", "polyline", "title"]);
  const node = svgTags.has(tag) ? document.createElementNS("http://www.w3.org/2000/svg", tag) : document.createElement(tag);
  for (const [k, val] of Object.entries(attrs)) {
    if (val === null || val === undefined || val === false) continue;
    if (k === "class") node.setAttribute("class", val);
    else if (k === "text") node.textContent = val;
    else if (k === "style" && typeof val === "object") {
      for (const [p, pv] of Object.entries(val)) {
        if (p.startsWith("--")) node.style.setProperty(p, String(pv));
        else node.style[p] = pv;
      }
    }
    else if (k.startsWith("on") && typeof val === "function") node.addEventListener(k.slice(2), val);
    else node.setAttribute(k, val === true ? "" : val);
  }
  for (const c of children.flat()) if (c !== null && c !== undefined) node.append(c);
  return node;
}

// A stepped legend: title, a row of equal swatches, and either the class breaks
// (ticks, one fewer than colours, set at the joins) or a word at each end (ends).
export function legend({ title, colors, ticks, ends, keys = [] }) {
  const root = el("div", { class: "viz-legend" });
  if (title) root.append(el("div", { class: "viz-legend-title", text: title }));
  if (colors && colors.length) {
    const n = colors.length;
    const scale = el("div", { class: "viz-scale", style: { "--n": n } });
    scale.append(el("div", { class: "viz-steps" }, colors.map((c) => el("div", { class: "viz-swatch", style: { background: c } }))));
    const marks = el("div", { class: "viz-ticks" });
    (ticks || []).forEach((t, i) => {
      if (t !== "" && t !== null) marks.append(el("span", { style: { left: `${((i + 1) / n) * 100}%` }, text: t }));
    });
    if (ends) marks.append(el("span", { class: "end start", text: ends[0] }), el("span", { class: "end stop", text: ends[1] }));
    scale.append(marks);
    root.append(scale);
  }
  for (const k of keys) {
    root.append(el("span", { class: "viz-key" }, el("i", { class: k.shape || "", style: k.color ? { background: k.color } : {} }), el("span", { text: k.label })));
  }
  return root;
}

// One tooltip per container. show(x, y, lines) with lines = [{strong}, {name}, "text"].
export function tooltip(container) {
  const tip = el("div", { class: "viz-tooltip", role: "status", hidden: true });
  container.append(tip);
  return {
    show(x, y, lines) {
      tip.replaceChildren(
        ...lines.map((l) => (typeof l === "string" ? el("div", { text: l }) : l.strong !== undefined ? el("strong", { text: l.strong }) : el("div", { class: "name", text: l.name })))
      );
      tip.hidden = false;
      const cw = container.clientWidth;
      const tw = tip.offsetWidth;
      const th = tip.offsetHeight;
      let left = x + 14;
      if (left + tw > cw - 4) left = Math.max(4, x - tw - 14);
      let top = y - th - 10;
      if (top < 4) top = y + 16;
      tip.style.left = `${left}px`;
      tip.style.top = `${top}px`;
    },
    hide() {
      tip.hidden = true;
    },
  };
}

// Defaults for Observable Plot charts in the house style.
export const plotStyle = {
  fontFamily: "var(--viz-font)",
  fontSize: "13px",
  color: "var(--viz-ink-2)",
  background: "transparent",
  overflow: "visible",
};
