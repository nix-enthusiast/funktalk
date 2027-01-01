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
children in a flyout on hover. The tree nests as deep as the content does —
`portals/internals/memory-management/allocation/slab-passing.md` is four
levels down and needs no special handling.

## Front matter

```toml
+++
title = "Handlers"
weight = 10
[taxonomies]
topics = ["Tables"]
[extra]
group = "Fundamentals"
summary = "One sentence, used by search and the link hover card."
preview_card_image = "/assets/handlers-card.png"
entries = true
toc = true
+++
```

- **`weight`** orders the entry in the rail, and it is **required** on every
  page and every `_index.md`: `partials/entries.html` interleaves a section's
  leaf pages with its subsections by weight, so a page without one sorts to
  the front of the tree.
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

    {% <code id="double" lang="funk" label="A function" run={true}> %}
    double: { x | x * 2 }
    print(double(21))
    {% </code> %}

`run={true}` adds a Run button. It executes through the handler registered for
that language in `static/runners.json`, so far `funk`. The output arrives as a second block with its own
copy and close actions. A fenced ``` block also gets a copy
button and a language tag, so plain Markdown is enough when you need no title.

`funk` fences get their colors from `syntaxes/funk.json`, and ` ```funk,name=Program ` gives a
plain fence a Run button.

### Callouts

    {% <callout kind="note"> %}
    An atom compares equal only to itself, never by name.
    {% </callout> %}

`kind` is `note`, `warning`, `tip` or `caution`.

### At a glance

    {% <infobox title="At a glance"> %}
    **Also called** — meta-methods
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

#### Chart types

A series is a line unless it says otherwise. `type` sets the shape, per series
or once at the top of the spec as the default for all of them:

    {
      "type": "bars",
      "series": [
        { "label": "copy" },
        { "label": "share" },
        { "label": "trend", "type": "spline" }
      ],
      "x": [1, 2, 3]
    }

| `type`   | shape |
| --- | --- |
| `line`   | straight segments with point markers — the default |
| `spline` | the same series smoothed through its points |
| `step`   | held flat until the next x — for values that change discretely |
| `area`   | a line with the area under it shaded in its own colour |
| `bars`   | vertical bars from the baseline |
| `points` | markers only, no connecting line — a scatter |

Mixing types in one chart is the point: bars for the measurement, a spline over
them for the trend. Several bar series share the x slot between them and each
takes its own lane, so grouped bars need no extra setting; the x axis gains half
a slot of air at both ends and the y axis keeps zero in view, because a bar is
only readable against its baseline.

`fill` shades under any line: `true` for a translucent tint of the series
colour, or a colour of your own. `area` is exactly `line` plus that tint. A
gradient is an object of stops, each `[position, colour]` from the top of the
plot to the bottom:

    { "label": "resident", "type": "area",
      "fill": { "stops": [[0, "rgba(43,93,184,0.45)"], [1, "rgba(43,93,184,0)"]] } }

#### A time axis

`time` switches the x scale from plain numbers to dates. x is then **seconds**
since the epoch — add `"ms": true` if your data is in milliseconds — and uPlot
picks the tick spacing and label format from the visible range on its own:

    {
      "time": true,
      "tz": "Europe/Istanbul",
      "x": [1735689600, 1735776000, 1735862400],
      "series": [{ "label": "builds", "data": [14, 22, 9] }]
    }

`tz` is an IANA zone name; without it the reader's own zone is used, which is
usually what a wiki wants. Without `time`, a column of epoch numbers prints as
`1.735689B` — this is the setting that fixes it.

#### Units, decimals and axis room

By default numbers are shortened (`1.2k`, `3.4M`) because axis room is scarce.
A `unit` or an explicit `decimals` turns that off, since `1.2k ms` reads worse
than `1200 ms`:

    { "label": "pause", "data": [12.4, 9.1], "unit": "ms", "decimals": 1 }

`unit`, `decimals` and `prefix` may sit on a series or on a scale (below); the
axis gutter is measured from the widest label the scale can actually produce, so
a long unit never gets clipped. `xunit` and `xdecimals` do the same for the x
axis. Set `"compact": false` to keep full numbers with no unit at all.

#### Two y axes

Series that measure different things must not share a scale. Name a second one
and the chart grows an axis on the right:

    {
      "x": [1, 2, 3],
      "series": [
        { "label": "latency", "data": [12, 14, 11], "unit": "ms" },
        { "label": "resident", "data": [180, 210, 205], "scale": "y2", "unit": "MB" }
      ],
      "scales": { "y2": { "label": "memory" } }
    }

`"axis": "right"` is shorthand for `"scale": "y2"`. Only the first scale draws
gridlines — two grids over one plot is unreadable.

#### Ranges, gaps and grid

`min`, `max`, `softMin`, `softMax` and `pad` bound the first y scale, or sit
inside `scales.<name>` for any other. A soft bound is used only until the data
passes it, which is how a baseline is kept in view without clamping a real
reading out of the picture.

`null` in a series is a gap, not a zero: the line breaks there, because joining
across it would invent a reading nobody took. `"spanGaps": true` on the series
joins anyway.

`"grid": false` drops the gridlines, `"rotate": -30` turns the x labels,
`xside` / `scales.<name>.side` move an axis (0 top, 1 right, 2 bottom, 3 left),
and `scales.<name>.dir: -1` inverts a scale's direction.

#### Bands, stacking and horizontal bars

A **band** shades the gap between two series — a high/low envelope, a
confidence interval. Name the two series; `fill` is optional:

    {
      "x": [1, 2, 3],
      "series": [
        { "label": "high", "data": [9, 11, 10] },
        { "label": "low",  "data": [4, 5, 4] }
      ],
      "bands": [{ "from": "high", "to": "low" }]
    }

`"stack": true` accumulates each series onto the one before it, so what is drawn
is a running total — for parts of a whole, as areas or as bars. Stacked fills are
opaque and the legend reads top of stack first, which is how a stack is read.

`"horizontal": true` turns the plot on its side: categories run down the left,
values along the bottom. It is the right shape for a ranked list, where the
labels are words rather than numbers.

#### Smoothing and trendlines

Both are transforms on the data, applied before the chart is drawn:

    { "label": "throughput", "data": [...], "smooth": 5, "trend": true }

`smooth` is a centred moving average over that many points, and it respects
gaps rather than averaging a null as zero. `trend` adds a second, dashed series
— the least-squares fit of the first — in the same colour, labelled
`"<label> trend"`.

#### Drawn forms and plugins

Some shapes cannot be an option object — they are painted on the canvas. Those
live in `js/chart-plugins.js`, which a page fetches only when one of its charts
asks for something in this section. Everything they draw uses the site's own
theme tokens, so a tooltip looks like the search dropdown and a candlestick's
red and green are the same red and green as the caution and tip callouts.

**Tooltip.** `"tooltip": true` swaps the live legend for a readout that follows
the cursor. Add `"legend": true` to keep both.

**Axis indicators.** `"axisIndicators": true` pins the hovered value to each
axis as a small chip.

**Annotations.** What happened, and when:

    "annotations": [
      { "x": 4, "x2": 6, "label": "rollout" },
      { "x": 9, "label": "cache warm", "color": "#b3261e" }
    ]

Leave out `x2` for a single rule instead of a shaded span.

**Bar labels.** `"labels": true` writes each bar's value above it, skipping any
label too wide for its own slot.

**Candlestick.** Four parallel arrays, and the x they share:

    { "x": [1, 2, 3],
      "ohlc": { "open": [...], "high": [...], "low": [...], "close": [...] } }

Rising and falling bodies use the theme's tip and error colours; `up` and
`down` at the top of the spec override them.

**Box and whisker.** Five arrays under `box`: `min`, `q1`, `median`, `q3`,
`max`. `color` sets the box colour.

**Timeline.** `"type": "timeline"`, one series per row, each with a `states`
array of names rather than numbers. `states` at the top of the spec maps a name
to a colour:

    { "type": "timeline", "x": [0, 1, 2],
      "series": [{ "label": "web", "states": ["ok", "warn", "ok"] }],
      "states": { "ok": "#1f6f5c", "warn": "#8a5a1f" } }

**Heatmap.** The one form that does not fit the series shape, because its cells
are bins rather than points — so it gets its own key:

    "columns": [
      { "x": 1, "bins": [0, 10, 20], "counts": [12, 44, 18] },
      { "x": 2, "bins": [0, 10, 20], "counts": [ 9, 38, 26] }
    ]

The ramp runs from `rampFrom` (default: the panel colour) to `rampTo`
(default: the accent).

**Bubble.** A `size` array beside `data` gives each point its own radius, scaled
by area rather than width.

**Direction.** An `angle` array turns each reading into an arrow, in degrees
clockwise from north.

#### Choosing colours

Nothing here is locked to the accent. `colors` at the top of a spec replaces
the whole palette; `color` on a series overrides just that one; `fill` takes a
colour or a gradient of stops. The drawn forms add `up` / `down` for
candlesticks, `states` for a timeline, `rampFrom` / `rampTo` for a heatmap, and
`color` on an annotation. Leave them all out and the chart derives its palette
from the reader's accent, which is usually the right answer for a wiki figure.

#### Every chart key

| key | on | means |
| --- | --- | --- |
| `x` | spec | the shared x values |
| `series` | spec | one entry per line, each with `label` and `data` |
| `type` | spec, series | `line` `spline` `step` `area` `bars` `points` |
| `title` `xlabel` `ylabel` | spec | headings |
| `colors` | spec | override the accent-derived palette |
| `time` `tz` `ms` | spec | date x axis, zone, millisecond input |
| `logX` `logY` | spec | log distribution |
| `min` `max` `softMin` `softMax` `pad` | spec, scale | bounds on the first y scale |
| `scales` | spec | per-scale `label` `unit` `decimals` `side` `dir` `log` and bounds |
| `grid` `rotate` `xside` | spec | axis furniture |
| `xunit` `xdecimals` | spec | x label formatting |
| `stack` `horizontal` `height` | spec | layout of the whole plot |
| `bands` | spec | `[{ from, to, fill, dir }]`, series named by label |
| `scale` `axis` | series | which y scale this series belongs to |
| `color` `width` `dash` | series | stroke |
| `fill` | series | `true`, a colour, or `{ "stops": [[at, colour], …] }` |
| `points` `pointSize` | series | marker visibility and size |
| `unit` `decimals` `prefix` | series | value formatting |
| `spanGaps` | series | join across nulls |
| `smooth` `trend` | series | moving average, least-squares line |
| `size` `angle` | series | bubble radius, arrow bearing |
| `tooltip` `axisIndicators` `labels` | spec | cursor readouts and bar values |
| `annotations` | spec | `[{ x, x2, label, color, fill }]` |
| `ohlc` `box` `columns` | spec | the drawn data forms |
| `up` `down` `states` `rampFrom` `rampTo` | spec | colours for the drawn forms |

Both Viz and uPlot load only on pages that use them.

### Media

    {{ <figure_image src="/assets/x.png" alt="…" label="Figure 1" caption="…" /> }}
    {{ <figure_video src="/assets/x.webm" poster="/assets/x.png" /> }}
    {{ <figure_video srcs=["/assets/x.webm", "/assets/x.mp4"] /> }}
    {{ <figure_audio src="/assets/x.wav" /> }}

`figure_image` takes PNG, JPEG, WebP, AVIF, **GIF** and **SVG**. An animated
GIF or WebP plays in place and keeps its frames in the lightbox; an SVG with
only a `viewBox` is given the block's width rather than collapsing to a default
box, and stays sharp at any zoom. The download action keeps the original
extension. The same formats are accepted for `extra.preview_card_image`: a
photo fills the card's image strip, a vector is fitted inside it rather than
cropped, and an animated file animates on the card and in the search
suggestions.

`figure_video` offers the browser whatever the page declares and lets it
choose. Nothing is whitelisted: each source is stamped with the MIME type its
extension implies — MP4, WebM, MOV, MKV, Ogg, MPEG, MPEG-TS, 3GP, AVI, WMV,
FLV, HLS and DASH are all named — and `canPlayType` decides. Use `srcs` to list
alternates in order of preference. A file no codec on the machine can decode
never paints a dead player: the frame is replaced by a card naming the format,
with a download link per source.

Images open in a lightbox; audio and video get a download action, and only one
media figure plays at a time.

### Embeds

    {{ <embed src="https://www.youtube.com/watch?v=aqz-KE-bpKQ" label="Video" caption="…" /> }}
    {{ <embed src="https://open.spotify.com/track/1301WleyT98MSxVHPZCA6M" height={152} /> }}

Paste the URL a reader would click; `js/embed.js` rewrites it to that
provider's embed URL — YouTube, Vimeo, Dailymotion, Spotify, Apple Music,
TikTok and SoundCloud. Nothing is fetched to do it: no oEmbed round trip and no
provider script, so a block costs one iframe and works in an offline build
preview. A `t=` in a YouTube URL is kept, and a provider that is not
recognised degrades to a link-out card rather than iframing an arbitrary page.

The frame reserves its space from the provider's ratio or fixed height, so the
article does not reflow when the iframe arrives. `height={…}` overrides that
height (audio players are not 16/9), and `copy="…"` sets what the block's copy
action hands out when the canonical page is a better share than the timestamped
URL — omit it and the block has no copy button.

### Tables

A Markdown table needs no block. `js/table.js` wraps it so a wide one scrolls
inside the column instead of widening the page on a phone; without JS it still
renders, it just overflows as before.

### Layout

    {% <tabs id="install"> %}
    {% <tab label="macOS"> %}brew install …{% </tab> %}
    {% </tabs> %}

    {% <expand label="Why one compound type?" symbol="add"> %}…{% </expand> %}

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

### Error pages

    {{ <error_block code="404" icon="explore_off" lead="No page at this address." /> }}

The block `content/40*.md` and `content/50*.md` are built from — a code, one
Material Symbols glyph and one line. The glyph has to be in the
`&icon_names=` list described below or it prints as its own name.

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
