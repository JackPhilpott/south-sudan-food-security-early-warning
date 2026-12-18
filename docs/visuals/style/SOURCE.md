# Where these files come from

`jp-viz.css` and `jp-viz.js` are verbatim copies of the shared house style for charts and maps on
jackphilpott.github.io, taken from that site's repository (`styles/viz/`) on 18 December 2026,
before the style was committed there. They are copied rather than linked so that this repo stands
on its own; when the site's copy changes, re-copy it here. Do not edit them here.

How the pages in `docs/visuals/` use them: the site switches light and dark with the classes
`quarto-light` and `quarto-dark` on `<body>`; the standalone pages here set that class themselves
from the reader's `prefers-color-scheme`, and a `?theme=light|dark` query overrides it (used for
screenshots). The fonts (Source Sans 3, Archivo, IBM Plex Mono, all under the SIL Open Font
Licence) load from Google Fonts, as on the site.
