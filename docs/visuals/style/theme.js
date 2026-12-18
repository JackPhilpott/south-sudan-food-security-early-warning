// Light or dark, the way the site does it: a class on <body> that jp-viz.css keys its colours off.
// The reader's setting decides; ?theme=light|dark overrides it (used for the screenshots).
// Loaded at the top of <body>, before anything paints.
(function () {
  const q = new URLSearchParams(location.search).get("theme");
  const mq = matchMedia("(prefers-color-scheme: dark)");
  const apply = (dark) => {
    document.body.classList.toggle("quarto-dark", dark);
    document.body.classList.toggle("quarto-light", !dark);
  };
  apply(q ? q === "dark" : mq.matches);
  if (!q) mq.addEventListener("change", (e) => apply(e.matches));
})();
