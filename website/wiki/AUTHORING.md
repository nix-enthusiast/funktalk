# Writing pages for the website

The tour, the language and "Inside FunkTalk" are made from `docs/` by `website/wiki.py`, so
change them there. This is about pages of their own in `content/`, such as `try.md`, and the
blocks they can have. In `docs/` only plain Markdown works, for GitHub shows those too.

Every page is a Markdown file under `content/`. Blocks are Zola components —
no page logic, no JavaScript to register.

## Where a page goes

| Location | Becomes |
| --- | --- |
| `content/<name>.md` | a plain page (help, style guide, error pages) |
| `content/portals/<portal>/_index.md` | a portal |
| `content/portals/<portal>/<entry>.md` | an entry in that portal |
| `content/portals/<portal>/<entry>/_index.md` | an entry that is also a parent |
| `content/<name>.<lang>.md` | the `<lang>` translation of that page |

An entry that is also a parent gets a chevron in the rail and shows its
children in a flyout on hover.

## Front matter

```toml
+++
title = "Structural sharing"
weight = 3
[taxonomies]
topics = ["Immutability"]
[extra]
group = "Foundations"
summary = "One sentence, used by search and the link hover card."
preview_card_image = "/assets/structural-sharing-card.png"
entries = true
toc = true
+++
```

- **`extra.summary`** feeds the hover card and the search result. Without it a
  link gets no card.
- **`extra.group`** puts a serif sub-heading above the entry in the rail. The
  heading appears wherever the value changes, so a group whose entries are not
  contiguous in `weight` order prints its heading more than once. Leave gaps
  when you number them (10, 20, 30) so a new entry can be slotted into a group
  without renumbering the ones after it. An entry with no `group` inherits the
  heading above it, which is rarely what you want.
- **`extra.preview_card_image`** is the hover card's image. Optional — a page
  without one gets a text-only card.
- **`extra.entries`** / **`extra.toc`** turn off the left rail or the page
  contents panel for that page.

## Blocks

Body components wrap content: `{% <name> %}` … `{% </name> %}`.
Self-closing ones take only attributes: `{{ <name attr="x" /> }}`.
Non-string values need braces: `run={true}`, `height={280}`.

### Code

    {% <code id="insert" lang="haskell" label="Persistent insert"> %}
    insert :: Ord k => k -> v -> Tree k v -> Tree k v
    {% </code> %}

`run={true}` adds a Run button. It executes through the handler registered for
that language in `static/runners.json`; the output arrives as a second block
with its own copy and close actions. A fenced ``` block also gets a copy
button and a language tag, so plain Markdown is enough when you need no title.

### Callouts

    {% <callout kind="note"> %}
    Persistence here is structural, not durable.
    {% </callout> %}

`kind` is `note`, `warning`, `tip` or `caution`.

### At a glance

    {% <infobox title="At a glance"> %}
    **Also called** — path copying
    {% </infobox> %}

Floats right. **One per page** — `js/infobox.js` drops any extra. Prose wraps
around it the way prose should; a structural block that would collide with it
— a callout, figure, fence, table or chart — starts below it instead, at full
width. Nothing is ever clipped or narrowed to make room.

### Diagrams and charts

    {% <graphviz id="path-copy" engine="dot" label="Figure 1" caption="…"> %}
    digraph G { a -> b; }
    {% </graphviz> %}

    {% <chart id="cost" label="Figure 2" caption="…"> %}
    { "series": [{ "label": "copy", "data": [1, 2, 3] }], "x": [1, 2, 3] }
    {% </chart> %}

#### Theme tokens in DOT

A DOT source is written once and read under whichever theme and accent colour
the reader has chosen, so colours are not spelled as hex. Write a token and
`js/graphviz.js` substitutes the live value before handing the source to Viz:

| Token | Is | Use it for |
| --- | --- | --- |
| `$BG` | the page background | text or arrowheads that sit *on* an accent fill |
| `$TX` | body text colour | node labels on an unfilled or panel-filled node |
| `$TX3` | muted text colour | secondary labels, edge labels, annotations |
| `$LINE` | the 1px border colour | node outlines and ordinary edges |
| `$PANEL` | the block's own fill | the default node fill, so a node reads as part of the block |
| `$ACC` | the reader's accent | the one or two nodes the figure is *about* |
| `$WARN`, `$TIP` | callout ink | a second and third meaning, when the accent is already spoken for |

Either `$ACC` or `${ACC}` works. The `$` is required — a bare `ACC` is left
alone, so a node genuinely named `BG` or `TX` survives.

The convention on this wiki: everything is `$PANEL` on `$LINE`, and the
subject of the diagram is `$ACC`. That reads as "these two nodes are new, the
rest was already there" without a legend, and it inverts correctly in dark
mode because both sides of the pair moved.

    node [style=filled, fillcolor="$PANEL", color="$LINE", fontcolor="$TX"]
    edge [color="$LINE"]
    "root'" [fillcolor="$ACC", fontcolor="$BG", color="$ACC"]

Set `bgcolor="transparent"` on the graph so the block's own background shows
through; a diagram that wants to opt out of theming entirely just writes hex.

#### Colour in charts

Charts are themed the same way, but through JSON rather than tokens — uPlot
gets real colour values, so `js/uplot.js` resolves them at render time and
redraws on a theme, accent or width change.

By default the series palette is **derived from the accent**: the accent is
converted to HSL and the hue rotated by a fixed set of offsets, with
saturation clamped to a readable band and lightness chosen per theme (darker
ink on light, lighter ink on dark). So a three-series chart is automatically
three distinguishable colours that belong to the reader's accent, and it
stays legible when they switch to dark.

Override it when the colours carry meaning:

    {
      "series": [
        { "label": "mutable array",   "stroke": "$ACC" },
        { "label": "persistent trie", "stroke": "#2f8f6b" },
        { "label": "full copy",       "stroke": "#8a3d52", "fill": "#8a3d5220" }
      ],
      "colors": ["#5b6b8c", "#2f8f6b", "#8a3d52"]
    }

- `stroke` on a series sets that one line; `fill` shades the area under it.
- `colors` replaces the whole derived palette, in series order.
- A theme token is accepted here too, so `"stroke": "$ACC"` pins one series to
  the accent while the rest stay derived.
- Axes, grid, title and legend are never author-set: they come from `$TX3`,
  `$LINE` and `$TX` so a chart cannot go unreadable in the other theme.

Charts also take `logY`, `logX`, `title`, `xlabel` and `ylabel`. Both Viz and
uPlot load only on pages that use them.

### Media

    {{ <figure_image src="/assets/x.png" alt="…" label="Figure 1" caption="…" /> }}
    {{ <figure_video src="/assets/x.webm" poster="/assets/x.png" /> }}
    {{ <figure_audio src="/assets/x.wav" /> }}

`figure_image` takes PNG, JPEG, WebP, **GIF** and **SVG**. A GIF animates in
place and keeps its frames in the lightbox; an SVG with only a `viewBox` is
given the block's width rather than collapsing to a default box, and stays
sharp at any zoom. The download action keeps the original extension.

Images open in a lightbox; audio and video get a download action, and only one
media figure plays at a time.

### Layout

    {% <tabs id="install"> %}
    {% <tab title="macOS"> %}brew install …{% </tab> %}
    {% </tabs> %}

    {% <expand label="Why not copy?" symbol="add"> %}…{% </expand> %}

    {% <columns size="regular"> %}left<--->right{% </columns> %}

`columns` splits on `<--->`; `size` is `small`, `regular` or `large` and sets
the first column's share.

### Console

    {{ <console id="scratch" lang="funk" label="Console" height={280} /> }}

An interactive prompt driven by the same runner registry as `run={true}` code
blocks, so `lang` must appear in `static/runners.json`. Arrow keys walk
history, Shift-Enter inserts a newline, and the prompt carries the accent
colour.

A console holds **one context for its whole session**, so variables and
functions persist between lines; **Clear** wipes the screen while **Reset**
discards the context. A code block runs in a fresh context each time — it is a
whole program, not a session. Both split stdout from stderr, and stderr is
shown in the error colour.

## Math

Inline `\\( O(\log n) \\)` and display `$$ … $$`. MathJax loads only when the
page contains math.

## Adding an icon

`static/fonts/icons.woff2` is a part of Material Symbols with only the icons that the website
uses, so that it is 4 KB and not 500. Any other name shows up as text. To add one, make that
file again from `material-symbols-outlined.woff2` with fonttools, and keep the names that are
there: add, arrow_upward, brightness_auto, check, chevron_right, close, cloud_off, dark_mode,
download, error, expand_more, format_list_bulleted, light_mode, link_off, lock, menu,
play_arrow, search, unfold_more.
