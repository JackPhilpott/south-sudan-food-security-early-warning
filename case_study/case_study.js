// The case-study page: mounts the visuals from docs/visuals/ and drives the story map from the
// scroll steps. closeread lays the steps out and switches which sticky is shown; this file only
// moves the map between rounds as the steps pass the middle of the screen, so the page needs no
// Observable runtime. Every map is a historical backtest (D5).
import * as V from "../docs/visuals/style/jp-viz.js";
import { mountMap } from "../docs/visuals/map.js";
import { mountStrips } from "../docs/visuals/strips.js";
import { mountPR } from "../docs/visuals/pr.js";
import { mountCalibration } from "../docs/visuals/calibration.js";

const base = new URL("../docs/visuals/", import.meta.url).href;
const byId = (id) => document.getElementById(id);

async function initVisuals() {
  const hero = byId("hero-map");
  const story = byId("story-map");
  const strips = byId("story-strips");
  const pr = byId("story-pr");
  const cal = byId("story-cal");
  const storyApi = story ? await mountMap(story, { base, round: "2023-06", controls: false, source: false }) : null;
  if (hero) await mountMap(hero, { base, round: "2023-02", source: false });
  const stripsApi = strips ? await mountStrips(strips, { base }) : null;
  const prApi = pr ? await mountPR(pr, { base, slider: false, counts: false, table: false, source: false }) : null;
  if (cal) await mountCalibration(cal, { base, table: false, source: false });
  // The budget set on the strips carries to the chart, so the two stickies tell one story.
  if (stripsApi && prApi) stripsApi.onChange((k) => prApi.setK(k, { silent: true }));
  return storyApi;
}

// Each step is wrapped by closeread in a .trigger whose box reaches from the previous step to the
// next, so exactly one trigger crosses the middle of the screen at a time.
function initSteps(storyApi) {
  const triggers = [...document.querySelectorAll(".cr-section .trigger")];
  const stage = byId("story-stage");
  let current = -1;
  const apply = (i) => {
    if (i === current || i < 0) return;
    current = i;
    // closeread lifts a step's attributes onto its .trigger wrapper, so the round is read there.
    const round = triggers[i].dataset.round || triggers[i].querySelector(".story-step")?.dataset.round;
    if (round && storyApi) storyApi.show(round);
    if (stage) stage.dataset.step = String(i + 1);
  };
  const io = new IntersectionObserver(
    (entries) => {
      const hit = entries.filter((e) => e.isIntersecting).map((e) => triggers.indexOf(e.target));
      if (hit.length) apply(Math.max(...hit));
    },
    { rootMargin: "-50% 0px -50% 0px", threshold: 0 }
  );
  triggers.forEach((t) => io.observe(t));

  // ?step=N scrolls the Nth step to the middle (used for screenshots); ?step=end goes to the foot.
  const want = new URLSearchParams(location.search).get("step");
  if (want) {
    const go = () => {
      if (want === "end") window.scrollTo({ top: document.documentElement.scrollHeight, behavior: "instant" });
      else triggers[+want - 1]?.scrollIntoView({ block: "center", behavior: "instant" });
    };
    go();
    setTimeout(go, 600);
  }
}

function initPage() {
  // closeread toggles a "presentation mode" that hides the captions on a bare "p" key; turn that off.
  window.addEventListener(
    "keydown",
    (e) => {
      if ((e.key === "p" || e.key === "P") && !e.ctrlKey && !e.metaKey && !e.altKey) e.stopPropagation();
    },
    true
  );
  // closeread moves between steps with the left and right arrow keys from its own counter, always
  // with a smooth scroll. Do the same from where the reader is, and jump when they ask for reduced motion.
  window.addEventListener(
    "keydown",
    (e) => {
      if ((e.key !== "ArrowRight" && e.key !== "ArrowLeft") || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
      // Stop closeread's own handler first, so that an arrow key on a slider or button moves only
      // that control and not the story (B23). Stopping propagation leaves the control's default action.
      e.stopPropagation();
      if (e.target.closest?.("input, select, textarea, button, [contenteditable]")) return;
      const triggers = [...document.querySelectorAll(".cr-section .trigger")];
      if (!triggers.length) return;
      const mid = window.innerHeight / 2;
      const centre = (t) => {
        const r = t.getBoundingClientRect();
        return r.top + r.height / 2;
      };
      const next = e.key === "ArrowRight" ? triggers.find((t) => centre(t) > mid + 4) : triggers.filter((t) => centre(t) < mid - 4).pop();
      if (!next) return;
      e.preventDefault();
      next.scrollIntoView({ block: "center", behavior: V.reducedMotion() ? "auto" : "smooth" });
    },
    true
  );
  // A link into the folded notes opens them.
  const openFor = (hash) => {
    if (!hash || hash.length < 2) return;
    const t = document.getElementById(decodeURIComponent(hash.slice(1)));
    const d = t?.closest("details") || (t?.tagName === "DETAILS" ? t : null);
    if (d) d.open = true;
  };
  document.addEventListener("click", (e) => {
    const a = e.target.closest?.('a[href^="#"]');
    if (a) openFor(a.getAttribute("href"));
  });
  window.addEventListener("hashchange", () => openFor(location.hash));
  openFor(location.hash);
}

initPage();
initVisuals().then(initSteps);
