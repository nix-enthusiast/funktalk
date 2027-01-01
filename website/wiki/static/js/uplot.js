// uplot — charts: series palette, shape (line/spline/step/area/bars/points),
// scales, axes, value formatting, bands, stacking, orientation, live legend.
// Contract in js/README.md: methods mix onto the page component and render()
// runs on every pass, so each module guards its own work.
(function () {
  // resolved once, while document.currentScript is still this file — the same
  // folder in the harness (js/) and in the Zola build (/js/)
  const HERE = (document.currentScript && document.currentScript.src) || '';
  const EXTRAS = HERE ? HERE.replace(/[^/]+$/, 'chart-plugins.js') : 'js/chart-plugins.js';
  let extrasReq = null;
  function loadExtras() {
    if (extrasReq) return extrasReq;
    extrasReq = new Promise((res) => {
      const s = document.createElement('script');
      s.src = EXTRAS;
      s.async = true;
      s.onload = res;
      s.onerror = res;
      document.head.appendChild(s);
    });
    return extrasReq;
  }
  // a spec only pays for the plugin file if it asks for something drawn
  function needsExtras(spec) {
    return !!(spec.tooltip || spec.axisIndicators || spec.labels || spec.ohlc || spec.box
      || spec.columns || (spec.annotations && spec.annotations.length)
      || String(spec.type || '').toLowerCase() === 'timeline'
      || (spec.series || []).some((s) => s.size || s.angle));
  }
  // Charts deferred because they had no width yet — a tab panel, a collapsed
  // section, an off-screen column. Nothing reliably announces "you are visible
  // now": a ResizeObserver does not fire when an element is unhidden at the
  // same width it was last measured at, and the code that unhid it may not know
  // a chart is in there. So the chart watches for its own width instead.
  const pending = new Set();
  let pollT = 0;
  function watch(host) {
    if (pollT) return;
    pollT = setTimeout(function tick() {
      pollT = 0;
      let ready = false;
      pending.forEach((el) => {
        if (!el.isConnected) pending.delete(el);
        else if (el.clientWidth) ready = true;
      });
      if (ready) host.renderCharts();
      if (pending.size) watch(host);
    }, 100);
  }
  window.FunkTalk = window.FunkTalk || { modules: [] };
  // registered by name, so a double script load replaces rather than duplicates
  window.FunkTalk.add = window.FunkTalk.add || function (m) {
    const at = window.FunkTalk.modules.findIndex((x) => x.name === m.name);
    if (at < 0) window.FunkTalk.modules.push(m); else window.FunkTalk.modules[at] = m;
  };
  window.FunkTalk.add({
    name: 'uplot',
    methods: {
      seriesPalette(accent, dark) {
        const n = parseInt(accent.slice(1), 16);
        const r = (n >> 16) / 255;
        const g = ((n >> 8) & 255) / 255;
        const b = (n & 255) / 255;
        const max = Math.max(r, g, b);
        const min = Math.min(r, g, b);
        const l = (max + min) / 2;
        const d = max - min;
        const sat = d === 0 ? 0 : d / (1 - Math.abs(2 * l - 1));
        let h = 0;
        if (d !== 0) {
          if (max === r) h = 60 * (((g - b) / d) % 6);
          else if (max === g) h = 60 * ((b - r) / d + 2);
          else h = 60 * ((r - g) / d + 4);
        }
        if (h < 0) h += 360;
        const S = Math.round(Math.max(0.35, Math.min(0.75, sat || 0.5)) * 100);
        const L = dark ? 66 : 44;
        return [0, 158, 292, 84, 214].map((off) => 'hsl(' + Math.round((h + off) % 360) + ' ' + S + '% ' + L + '%)');
      },
      // a translucent twin of a series colour, for area/bar fills. Palette
      // colours arrive as hsl() and author colours as hex, so handle both
      // rather than assuming one syntax.
      alphaColor(c, a) {
        const s = String(c).trim();
        if (s[0] === '#') {
          const h = s.length < 6 ? s.slice(1).split('').map((x) => x + x).join('') : s.slice(1, 7);
          return 'rgba(' + parseInt(h.slice(0, 2), 16) + ',' + parseInt(h.slice(2, 4), 16) + ',' + parseInt(h.slice(4, 6), 16) + ',' + a + ')';
        }
        if (/^(rgb|hsl)a?\(/i.test(s)) {
          const fn = s.slice(0, s.indexOf('(')).replace(/a$/i, '');
          const inner = s.slice(s.indexOf('(') + 1, s.lastIndexOf(')')).trim();
          if (inner.indexOf(',') > -1) return fn + 'a(' + inner.split(',').slice(0, 3).map((x) => x.trim()).join(',') + ',' + a + ')';
          return fn + '(' + inner.split('/')[0].trim() + ' / ' + a + ')';
        }
        return s;
      },
      // uPlot draws a straight line unless the series hands it a path builder.
      // bars is the only shape that has to know about its neighbours: N bar
      // series share one x slot, so each takes 1/N of it and is shifted into
      // its own lane — otherwise they stack on top of each other. Stacked bars
      // want the opposite (one lane, drawn back to front), so they pass nb=1.
      seriesPaths(kind, nb, bi, horiz) {
        const U = window.uPlot;
        const P = U && U.paths;
        if (!P) return null;
        if (kind === 'spline' || kind === 'area-spline') return P.spline ? P.spline() : null;
        if (kind === 'step' || kind === 'stepped') return P.stepped ? P.stepped({ align: 1 }) : null;
        if (kind === 'points' || kind === 'scatter') return () => null;
        if (kind !== 'bars') return null;
        const build = P.bars ? P.bars({ size: [0.85 / Math.max(1, nb), 60] }) : null;
        if (!build || nb < 2 || typeof Path2D === 'undefined' || typeof DOMMatrix === 'undefined') return build;
        return (u, sidx, i0, i1) => {
          const res = build(u, sidx, i0, i1);
          if (!res) return res;
          const xs = u.data[0];
          const j = i1 > i0 ? i0 + 1 : i0;
          const slot = Math.abs(u.valToPos(xs[j], 'x', true) - u.valToPos(xs[i0], 'x', true))
            || (horiz ? u.bbox.height : u.bbox.width);
          const d = (bi - (nb - 1) / 2) * (slot * 0.85 / nb);
          const shift = (p) => {
            if (!p) return p;
            const q = new Path2D();
            q.addPath(p, new DOMMatrix().translate(horiz ? 0 : d, horiz ? d : 0));
            return q;
          };
          return { stroke: shift(res.stroke), fill: shift(res.fill), clip: res.clip, band: res.band };
        };
      },
      // One number formatter per (unit, decimals) pair. Compact k/M/B suffixes
      // stay the default because axis room is scarce, but a unit or an explicit
      // decimals count turns them off: "1.2k ms" reads worse than "1200 ms".
      numFmt(o) {
        o = o || {};
        const unit = o.unit ? (o.unitSpace === false ? '' : ' ') + o.unit : '';
        const pre = o.prefix || '';
        const dec = o.decimals;
        const compact = o.compact !== false && !o.unit && dec == null;
        const trim = (v) => String(+(+v).toFixed(6));
        return (v) => {
          if (v == null) return '';
          let s;
          if (compact) {
            const n = Math.abs(v);
            if (n >= 1e9) s = trim(v / 1e9) + 'B';
            else if (n >= 1e6) s = trim(v / 1e6) + 'M';
            else if (n >= 1e3) s = trim(v / 1e3) + 'k';
            else s = trim(v);
          } else s = dec == null ? trim(v) : (+v).toFixed(dec);
          return pre + s + unit;
        };
      },
      // uPlot takes a range as {min,max} descriptors, so soft bounds and padding
      // are declarative. mode 2 = "use soft unless the data pushes past it",
      // which is how a baseline is kept in view without clamping real data out.
      scaleRange(cfg, baseline) {
        cfg = cfg || {};
        if (cfg.min != null && cfg.max != null) return [cfg.min, cfg.max];
        const pad = cfg.pad == null ? 0.1 : cfg.pad;
        const r = { min: { pad: pad }, max: { pad: pad } };
        if (baseline) { r.min.soft = 0; r.min.mode = 2; r.max.soft = 0; r.max.mode = 2; }
        if (cfg.softMin != null) { r.min.soft = cfg.softMin; r.min.mode = cfg.softMinMode == null ? 2 : cfg.softMinMode; }
        if (cfg.softMax != null) { r.max.soft = cfg.softMax; r.max.mode = cfg.softMaxMode == null ? 2 : cfg.softMaxMode; }
        if (cfg.min != null) { r.min.soft = cfg.min; r.min.mode = 1; r.min.pad = 0; }
        if (cfg.max != null) { r.max.soft = cfg.max; r.max.mode = 1; r.max.pad = 0; }
        return r;
      },
      // Centred moving average. Nulls are gaps, not zeroes, so a window that
      // straddles one averages what it has rather than pulling the line down.
      smoothData(arr, win) {
        const n = arr.length;
        const half = Math.max(1, Math.floor(win / 2));
        const out = new Array(n);
        for (let i = 0; i < n; i++) {
          if (arr[i] == null) { out[i] = null; continue; }
          let sum = 0, cnt = 0;
          for (let j = Math.max(0, i - half); j <= Math.min(n - 1, i + half); j++) {
            if (arr[j] != null) { sum += arr[j]; cnt++; }
          }
          out[i] = cnt ? sum / cnt : null;
        }
        return out;
      },
      // Least-squares fit, evaluated at every x so the result is a plain series
      trendData(xs, ys) {
        let n = 0, sx = 0, sy = 0, sxy = 0, sxx = 0;
        for (let i = 0; i < ys.length; i++) {
          const y = ys[i], x = xs[i];
          if (y == null || x == null) continue;
          n++; sx += x; sy += y; sxy += x * y; sxx += x * x;
        }
        if (n < 2) return ys.map(() => null);
        const slope = (n * sxy - sx * sy) / (n * sxx - sx * sx) || 0;
        const icept = (sy - slope * sx) / n;
        return xs.map((x) => (x == null ? null : slope * x + icept));
      },
      // A gradient fill has to be built against the plot box, which only exists
      // at draw time — so it is handed to uPlot as a function, not a colour.
      gradFill(stops, horiz) {
        const list = stops.map((s) => (Array.isArray(s) ? { at: s[0], color: s[1] } : s));
        return (u) => {
          const b = u.bbox || {};
          const a = horiz ? b.left : b.top;
          const len = horiz ? b.width : b.height;
          // uPlot asks for the fill once before the plot box is measured, and
          // createLinearGradient throws on a non-finite coordinate — fall back
          // to the first stop until there is a box to run the ramp across
          if (!isFinite(a) || !isFinite(len) || len <= 0) return list[0] ? list[0].color : 'transparent';
          const g = horiz
            ? u.ctx.createLinearGradient(a, 0, a + len, 0)
            : u.ctx.createLinearGradient(0, a, 0, a + len);
          list.forEach((s) => { try { g.addColorStop(s.at, s.color); } catch (e) {} });
          return g;
        };
      },
      renderCharts(force) {
        const r = this.rootRef.current;
        if (!r || !window.uPlot) return;
        const U = window.uPlot;
        const dark = this.effectiveTheme() === 'dark';
        const t = this.themeTokens(dark);
        const accent = this.toHex(getComputedStyle(r).getPropertyValue('--a').trim() || '#2b5db8');
        const key = (dark ? 'd' : 'l') + accent;
        r.querySelectorAll('[data-chart]').forEach((pre) => {
          const id = pre.getAttribute('data-chart');
          const target = r.querySelector('[data-chart-target="' + id + '"]');
          if (!target) return;
          // uPlot draws to a fixed pixel canvas, so a chart sized before the rails
          // settle stays narrow forever. Watch the container and redraw on width
          // change; the stamp below makes the redraw a no-op when nothing moved.
          if (!target.getAttribute('data-observed') && window.ResizeObserver) {
            target.setAttribute('data-observed', '1');
            let last = 0;
            const ro = new ResizeObserver(() => {
              const now = Math.round(target.clientWidth || 0);
              // an empty target always redraws: a chart deferred while it was
              // hidden comes back to the same width it was observed at, and a
              // width-delta guard alone would suppress its only chance to draw
              const blank = !target.firstChild;
              if (!now || (!blank && Math.abs(now - last) < 2)) return;
              last = now;
              cancelAnimationFrame(target.__chartRaf);
              target.__chartRaf = requestAnimationFrame(() => this.renderCharts());
            });
            ro.observe(target);
          }
          target.style.width = '100%';
          // a hidden target (an unselected tab panel) measures 0. Drawing then
          // would bake the 240px floor in and stamp it as done, so defer: leave
          // it unstamped and let the pass that follows the panel being shown
          // draw it at its real width.
          if (!target.clientWidth) {
            target.removeAttribute('data-rendered');
            pending.add(target);
            watch(this);
            return;
          }
          pending.delete(target);
          const w = Math.max(240, Math.round(target.clientWidth || 0));
          const stamp = key + ':' + w;
          if (!force && target.getAttribute('data-rendered') === stamp) return;
          let spec;
          try { spec = JSON.parse(pre.textContent); } catch (err) {
            target.textContent = 'Chart data is not valid JSON.';
            return;
          }
          const extras = window.FunkTalk.chartExtras;
          if (needsExtras(spec) && !extras) {
            // leave the target unstamped: the script's own load handler re-runs
            // the pass, and this chart draws then
            loadExtras().then(() => { if (this.runModules) this.runModules(); });
            return;
          }
          const orig = spec;
          if (extras) spec = extras.preprocess(spec);
          const palette = spec.colors && spec.colors.length ? spec.colors : this.seriesPalette(accent, dark);
          const FONT = '12px Helvetica, Arial, sans-serif';
          const xs = spec.x || [];
          const horiz = !!spec.horizontal;

          // ---- series preparation -------------------------------------------
          // Author order is the source of truth for colour and legend, so each
          // entry keeps the index it was written at; derived series (trendlines)
          // borrow their parent's.
          let sers = (spec.series || []).map((s2, i) => Object.assign({}, s2, {
            pi: i,
            data: s2.smooth ? this.smoothData(s2.data || [], s2.smooth) : (s2.data || [])
          }));
          const trends = [];
          sers.forEach((s2) => {
            if (!s2.trend) return;
            trends.push(Object.assign({}, s2, {
              label: (s2.label || '') + ' trend',
              type: 'line',
              data: this.trendData(xs, s2.data),
              dash: s2.trendDash || [5, 4],
              width: 1.5,
              points: false,
              fill: undefined,
              trend: false
            }));
          });
          sers = sers.concat(trends);

          // Stacking accumulates each series onto the one before it, so what is
          // drawn is a running total. Drawing then has to go back to front, or
          // the tallest band paints over everything under it.
          const stacked = !!spec.stack && sers.length > 1;
          if (stacked) {
            const acc = new Array(xs.length).fill(0);
            sers = sers.map((s2) => {
              if (s2.dash) return s2; // a trendline is not part of the stack
              const d2 = s2.data.map((v, i) => (v == null ? null : (acc[i] += v)));
              return Object.assign({}, s2, { data: d2, fill: s2.fill == null ? true : s2.fill });
            });
          }
          const order = sers.map((s2, i) => i);
          if (stacked) order.reverse();

          const kinds = sers.map((s2) => String(s2.type || spec.type || 'line').toLowerCase());
          // grouped bars take a lane each; stacked bars share one
          const nb = stacked ? 1 : kinds.filter((k2) => k2 === 'bars').length;
          const step = xs.length > 1 ? Math.abs(xs[1] - xs[0]) : 1;

          // Each series names the y scale it belongs to. A second key is what
          // makes a second axis: unrelated units share an x but never a scale.
          const skey = sers.map((s2) => s2.scale || (s2.axis === 'right' ? 'y2' : 'y'));
          const yKeys = [];
          order.forEach((i) => { if (yKeys.indexOf(skey[i]) < 0) yKeys.push(skey[i]); });
          const scaleCfg = (k2) => Object.assign(
            {},
            k2 === yKeys[0] ? { min: spec.min, max: spec.max, softMin: spec.softMin, softMax: spec.softMax, pad: spec.pad } : {},
            (spec.scales || {})[k2] || {}
          );
          const fmtOf = {};
          yKeys.forEach((k2) => {
            const s2 = sers[skey.indexOf(k2)] || {};
            const c = scaleCfg(k2);
            fmtOf[k2] = this.numFmt({
              unit: c.unit != null ? c.unit : s2.unit,
              decimals: c.decimals != null ? c.decimals : s2.decimals,
              prefix: c.prefix != null ? c.prefix : s2.prefix,
              compact: c.compact
            });
          });

          const data = [xs].concat(order.map((i) => sers[i].data));
          const timeX = !!spec.time;
          const xFmt = this.numFmt({ unit: spec.xunit, decimals: spec.xdecimals });
          const gridOn = spec.grid !== false;
          const axisBase = {
            stroke: t['--tx3'],
            grid: { stroke: t['--bd'], width: 1, show: gridOn },
            ticks: { stroke: t['--bd'], width: 1 },
            font: FONT
          };

          // uPlot's default 50px gutter clips wide labels, so size each y axis
          // from the widest tick its own scale can produce
          const probe = document.createElement('canvas').getContext('2d');
          probe.font = FONT;
          const widthFor = (k2) => sers.reduce((acc, s2, i) => (
            skey[i] !== k2 ? acc : (s2.data || []).reduce((w3, v) => {
              const t2 = v == null ? 0 : probe.measureText(fmtOf[k2](v)).width;
              return t2 > w3 ? t2 : w3;
            }, acc)
          ), 0);

          // ori 1 turns an axis vertical. Swapping both is what makes bars run
          // left-to-right: categories down the side, values along the bottom.
          const scales = { x: Object.assign(
            { time: timeX, ori: horiz ? 1 : 0, dir: spec.xdir != null ? spec.xdir : (horiz ? -1 : 1) },
            spec.logX ? { distr: 3 } : {}
          ) };
          if (nb && !spec.logX && !timeX) scales.x.range = (u, mn, mx) => [mn - step * 0.6, mx + step * 0.6];
          yKeys.forEach((k2) => {
            const cfg = scaleCfg(k2);
            const log = cfg.log || (k2 === yKeys[0] && spec.logY);
            // bars and filled areas are both read against a baseline: without
            // zero in view the shading is cut off at the axis and the eye reads
            // a chopped block instead of a quantity
            const baseline = !log && sers.some((s2, i) => skey[i] === k2 && (
              kinds[i] === 'bars' || kinds[i] === 'area' || kinds[i] === 'area-spline' || s2.fill === true
            ));
            scales[k2] = Object.assign(
              log ? { distr: 3 } : { range: this.scaleRange(cfg, baseline) },
              { ori: horiz ? 0 : 1, dir: cfg.dir != null ? cfg.dir : 1 }
            );
          });

          const opts = {
            width: w,
            height: spec.height || Math.round(Math.min(320, Math.max(220, w * 0.42))),
            title: spec.title || undefined,
            cursor: { y: true },
            legend: { live: true },
            scales: scales,
            axes: [Object.assign({ scale: 'x', label: spec.xlabel }, axisBase,
              spec.rotate ? { rotate: spec.rotate } : {},
              { side: spec.xside != null ? spec.xside : (horiz ? 3 : 2) },
              horiz ? { size: Math.ceil(probe.measureText(String(xs[0])).width) + 26 } : {},
              timeX ? {} : { values: (u, sp) => sp.map(xFmt) }
            )].concat(yKeys.map((k2, i) => {
              const cfg = scaleCfg(k2);
              const s2 = sers[skey.indexOf(k2)] || {};
              // a horizontal chart's value axis runs along the bottom, where
              // uPlot's own default height is right — and an explicit
              // `size: undefined` is not "use the default", it drops the axis
              return Object.assign({ scale: k2 }, axisBase, horiz ? {} : { size: Math.ceil(widthFor(k2)) + 18 }, {
                // a second axis opposite the first, and only the first draws
                // gridlines — two grids over one plot is unreadable
                side: cfg.side != null ? cfg.side : (horiz ? (i === 0 ? 2 : 0) : (i === 0 ? 3 : 1)),
                grid: { stroke: t['--bd'], width: 1, show: gridOn && i === 0 },
                label: i === 0 ? (spec.ylabel || cfg.label) : (cfg.label || s2.unit),
                values: (u, sp) => sp.map(fmtOf[k2])
              });
            })),
            series: [{ label: spec.xlabel || 'x' }].concat((() => {
              let bi = -1;
              return order.map((oi, slot) => {
                const s2 = sers[oi];
                const c = s2.color || s2.stroke || palette[s2.pi % palette.length];
                const kind = kinds[oi];
                const bar = kind === 'bars';
                if (bar && !stacked) bi += 1;
                const grad = s2.fill && typeof s2.fill === 'object' && s2.fill.stops;
                const wantFill = s2.fill === true || bar || kind === 'area' || kind === 'area-spline';
                const dots = kind === 'points' || kind === 'scatter';
                const f = fmtOf[skey[oi]];
                // a stack is read as adjoining blocks, so its fills have to be
                // opaque; a plain area is a tint over the gridlines
                const alpha = stacked ? 0.85 : (bar ? 0.7 : 0.15);
                return {
                  label: s2.label,
                  scale: skey[oi],
                  stroke: c,
                  width: s2.width != null ? s2.width : (bar ? 1 : 2),
                  paths: this.seriesPaths(kind, nb, stacked ? 0 : bi, horiz) || undefined,
                  // a null run is a gap by default: joining across it invents a
                  // reading that was never taken
                  spanGaps: !!s2.spanGaps,
                  dash: s2.dash || undefined,
                  value: (u, v) => (v == null ? '--' : f(v)),
                  fill: grad ? this.gradFill(s2.fill.stops, horiz)
                    : (typeof s2.fill === 'string' ? s2.fill
                      : (wantFill ? this.alphaColor(c, alpha) : undefined)),
                  points: {
                    show: s2.points === false ? false : (s2.points === true ? true : !bar && !stacked),
                    size: s2.pointSize || (dots ? 6 : 5),
                    stroke: c,
                    fill: dots ? c : t['--bg']
                  }
                };
              });
            })())
          };

          // Bands shade the gap between two series — a high/low envelope. The
          // author names series by label; uPlot wants 1-based indices into the
          // series array, which stacking may have reordered.
          if (spec.bands && spec.bands.length) {
            const at = (ref) => {
              if (typeof ref === 'number') return order.indexOf(ref) + 1;
              const i = sers.findIndex((s2) => s2.label === ref);
              return i < 0 ? -1 : order.indexOf(i) + 1;
            };
            const bands = spec.bands.map((b) => {
              const hi = at(b.from), lo = at(b.to);
              if (hi < 1 || lo < 1) return null;
              const c = b.fill || this.alphaColor(
                sers[order[hi - 1]].color || palette[sers[order[hi - 1]].pi % palette.length], 0.12
              );
              return Object.assign({ series: [hi, lo], fill: c }, b.dir ? { dir: b.dir } : {});
            }).filter(Boolean);
            if (bands.length) opts.bands = bands;
          }
          if (timeX && spec.tz && U.tzDate) opts.tzDate = (ts) => U.tzDate(new Date(ts * (spec.ms ? 1 : 1e3)), spec.tz);
          if (spec.ms) opts.ms = 1;

          if (extras) {
            const dfmt = U.fmtDate ? U.fmtDate('{YYYY}-{MM}-{DD} {HH}:{mm}') : null;
            extras.augment({
              spec: spec,
              orig: orig,
              opts: opts,
              t: t,
              palette: palette,
              accent: accent,
              kinds: kinds,
              fmt: {
                x: (u, v) => (timeX && dfmt ? dfmt(new Date(v * (spec.ms ? 1 : 1e3))) : xFmt(v)),
                y: (u, v) => fmtOf[yKeys[0]](v),
                for: (k2) => fmtOf[k2] || fmtOf[yKeys[0]]
              }
            });
          }

          target.textContent = '';
          try {
            new U(opts, data, target);
            target.querySelectorAll('.u-title, .u-legend, .u-label').forEach((el) => { el.style.color = t['--tx2']; });
            target.querySelectorAll('.u-legend .u-value').forEach((el) => {
              el.style.color = t['--tx'];
              el.style.fontFamily = "'IBM Plex Mono', ui-monospace, monospace";
            });
            target.setAttribute('data-rendered', stamp);
          } catch (err) {
            target.textContent = 'Chart failed to render.';
          }
        });
      }
    },
    render: function () {
    this.renderCharts();
    }
  });
})();
