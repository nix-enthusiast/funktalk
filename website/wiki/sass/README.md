# sass/ — the stylesheet

Zola compiles `sass/site.scss` to `public/site.css` itself (`compile_sass`),
so there is no CSS build step and the site still loads **one** stylesheet.

The parts are Sass **partials** — the leading underscore is what stops Zola
emitting each one as its own file. `site.scss` is only a list of imports.

| Partial | Owns |
| --- | --- |
| `_01-tokens` | theme tokens (light/dark), reset, link colours, keyframes |
| `_02-header` | site header: brand, search field, settings trigger |
| `_03-popovers` | popover panels: main menu, appearance, language |
| `_04-layout` | page frame: the two rails, entries tree, page TOC |
| `_05-article` | prose: headings, tables, byline, footer |
| `_06-blocks` | blocks: code, media, callouts, infobox, tabs, expand, columns |
| `_07-overlays` | floating layers: zoom lightbox, hover card, portal cards |
| `_08-responsive` | the three width steps (1180 / 820) |
| `_09-drawer` | narrow-screen drawer and the search spotlight |
| `_10-syntax` | Giallo highlighting — classes Zola generates, not ours |
| `_11-collapse` | collapse / restore / filter, docked menu, later fixes |
| `_12-perf` | `content-visibility` and paint containment |
| `_13-motion` | `prefers-reduced-motion` |
| `_14-home` | the main page only: orb, arcs, claim cards, destinations |

## House rules

**Import order is the cascade.** Later partials legitimately override earlier
ones — `_08-responsive` after `_04-layout`, `_11-collapse`'s accumulated fixes
after the base rules. Changing a file's position is a deliberate act.

**Sass is used only to concatenate.** No variables, nesting or mixins: theming
happens at runtime through the custom properties in `_01-tokens`, which a
preprocessor cannot do. Keeping the contents plain CSS means the partials can
be read, moved or dropped without learning a build.

Two syntax traps if you paste CSS in: Sass reads `//` as a comment, so any
`url()` containing a protocol must be **quoted** (the search icon's data URI
already is), and `#{` starts interpolation.

**Never give a `<body>` state flag the same name as an element class.** While
the docked menu box was `.menu-docked` *and* `body.menu-docked` existed,
`.menu-docked a` matched every link in the document.

## harness.css

`harness.css` at the project root is a **generated** concatenation of these
partials, for `harness.html` only — a plain test rig with no Zola to compile
Sass. Regenerate it after editing a partial; the real site never loads it.

**Strip the `//` lines when you concatenate.** `//` is a Sass comment, not a
CSS one: pasted verbatim, the browser reads the comment as a selector list
and error-recovers by swallowing the rule that follows it. That is how the
base `.hero { display: grid }` rule went missing on 6 Sep, leaving the main
page's three columns stacked. `replace(/^[ \t]*\/\/.*$/gm, '')` per partial.

## Layering

The z-index scale lives in one place, at the end of `_01-tokens.scss`.

`position: sticky` and `position: fixed` create stacking contexts, so a
flyout inside a sticky rail cannot escape that rail's layer however high its
own z-index is. That is why `.entries` / `.toc` carry `z-index: 30`: without
it the rails sat in the same layer as article content, and anything later in
the DOM — lists, MathJax output, video, Graphviz SVG — painted over the
flyouts.

**Leave z-index unset on anything inside the article.** Content sits below
30 by design; a positive value there paints over the rails and reintroduces
the same bug.
