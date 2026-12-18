// The entry strips (D22): one dot per entry for the final model and for FEWS NET's projection,
// filled when that forecast caught it at the current alert budget, with a false-alarm count.
// mountStrips(root, opts) returns {setK, k, onChange}. FEWS NET's projection has one operating
// point, so its strip stays at its own number of flags.
import * as V from "./style/jp-viz.js";
import { el, button, pct1, count, testRows } from "./common.js";

export async function mountStrips(root, opts = {}) {
  const o = { base: "./", slider: true, k: null, ...opts };
  const T = await testRows(o.base);
  const { N, EVENTS, CURVES, FEWS } = T;
  let k = o.k ?? FEWS.flags;
  const listeners = [];
  root.classList.add("jpv", "viz-strips");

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

  const STRIPS = [
    { key: "h", name: "Final model", color: T.SERIES[0].color, fixed: null },
    { key: "fews", name: "FEWS NET's own projection", color: V.ink, fixed: FEWS },
  ];
  const box = el("div", "strips");
  const parts = {};
  for (const s of STRIPS) {
    const strip = el("div", "strip");
    const head = el("div", "strip-head");
    const cnt = el("span", "strip-count");
    head.append(el("span", "strip-name", s.name), cnt);
    const dots = el("div", "dots");
    dots.style.setProperty("--c", s.color);
    dots.setAttribute("role", "img");
    for (let i = 0; i < EVENTS; i++) dots.append(el("i"));
    strip.append(head, dots);
    box.append(strip);
    parts[s.key] = { cnt, dots };
  }
  root.append(box);

  function render() {
    if (out) out.textContent = `${k} of ${N} (${pct1(k / N)})${k === FEWS.flags ? ": as many as FEWS NET flagged" : ""}`;
    if (range && +range.value !== k) range.value = String(k);
    for (const s of STRIPS) {
      const flags = s.fixed ? s.fixed.flags : k;
      const hits = s.fixed ? s.fixed.hits : CURVES.h[k - 1].hits;
      const { cnt, dots } = parts[s.key];
      [...dots.children].forEach((d, i) => d.classList.toggle("on", i < Math.round(hits)));
      const fa = flags - hits;
      cnt.textContent = `${flags} flags${s.fixed ? " (its own number)" : ""}: ${count(hits)} of ${EVENTS} entries caught, ${count(fa)} false alarm${fa === 1 ? "" : "s"}`;
      dots.setAttribute("aria-label", `${count(hits)} of ${EVENTS} entries caught`);
    }
  }
  function setK(nk, { silent = false } = {}) {
    k = Math.min(N, Math.max(1, Math.round(nk)));
    render();
    if (!silent) for (const cb of listeners) cb(k);
  }
  render();
  return {
    setK,
    get k() {
      return k;
    },
    onChange: (cb) => listeners.push(cb),
    T,
  };
}
