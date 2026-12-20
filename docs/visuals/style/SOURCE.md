# Where these files come from

`jp-viz.css` and `jp-viz.js` are verbatim copies of the shared house style for charts and maps on
jackphilpott.github.io, taken from that site's repository (`styles/viz/`): `jp-viz.js` on 18
December 2026, before the style was committed there, and `jp-viz.css` on 20 December 2026 from
the site's commit `10e9319` (the water ramp re-spaced so that water-4 reaches 3:1 on the light
page; the vegetation ramp's greener side turned blue-green for colour-blind readers). They are
copied rather than linked so that this repo stands on its own; when the site's copy changes,
re-copy it here. Do not edit them here.

`theme.scss` and `theme-dark.scss` are verbatim copies of the site's Quarto theme (its `styles/`
folder), taken for the case-study page in `case_study/`, which renders with the same theme as
the site so that it can move there unchanged: `theme-dark.scss` on 18 December 2026 and
`theme.scss` on 20 December 2026 from the same commit `10e9319`. The same rule applies: re-copy,
never edit. `viz-modules.css` (the visuals' own styles, scoped to the modules), `pages.css` (the
standalone pages' layout) and `theme.js` (their light/dark switch) are this repo's own.

How the pages in `docs/visuals/` use them: the site switches light and dark with the classes
`quarto-light` and `quarto-dark` on `<body>`; the standalone pages here set that class themselves
from the reader's `prefers-color-scheme`, and a `?theme=light|dark` query overrides it (used for
screenshots). The fonts (Source Sans 3, Archivo, IBM Plex Mono, all under the SIL Open Font
Licence) load from Google Fonts, as on the site.
