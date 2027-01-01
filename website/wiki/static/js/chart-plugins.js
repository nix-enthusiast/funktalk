// chart-plugins — the parts of a chart that cannot be an option object:
// tooltips, annotations, axis indicators, bar labels, and the four data forms
// that are drawn rather than plotted (candlestick, box & whisker, timeline,
// heatmap) plus per-point bubbles.
//
// Loaded by js/uplot.js only when a chart on the page asks for one of them, so
// an article with a line chart never pays for the candlestick renderer.
//
// Everything drawn here reads the same theme tokens the rest of the site uses:
// --bg / --bd / --tx / --tx2 / --p1 / --p2 / --a. A plugin that shipped its own
// palette would be the one element on the page that ignores the theme switch.
(function () {
  const L = (window.FunkTalk = window.FunkTalk || {});

  // uPlot's canvas is sized in DEVICE pixels and its context is never scaled,
  // so bbox/valToPos are device px and a "13px" font would render at 13 device
  // px — half-size on a 2x display. Everything painted here goes through these
  // two helpers so canvas type matches the 13px the rest of the site uses.
  const ratio = () => (window.uPlot && window.uPlot.pxRatio) || window.devicePixelRatio || 1;
  const setFont = (c, px, weight) => {
    c.font = (weight ? weight + ' ' : '') + Math.round(px * ratio()) + 'px Helvetica, Arial, sans-serif';
  };
  const px = (n) => n * ratio();

  const num = (v) => (v == null ? null : +v);
  const arr = (a) => (Array.isArray(a) ? a : []);
  const clamp01 = (v) => (v < 0 ? 0 : v > 1 ? 1 : v);

  // mix two hex/rgb colours — used for the heatmap ramp, which has to be built
  // from theme colours rather than a canned viridis
  function mix(a, b, f) {
    const p = (c) => {
      c = String(c).trim();
      if (c[0] === '#') {
        const h = c.length < 6 ? c.slice(1).split('').map((x) => x + x).join('') : c.slice(1, 7);
        return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
      }
      const m = c.match(/[\d.]+/g) || [0, 0, 0];
      return [+m[0], +m[1], +m[2]];
    };
    const x = p(a), y = p(b);
    return 'rgb(' + x.map((v, i) => Math.round(v + (y[i] - v) * f)).join(',') + ')';
  }

  // ---------------------------------------------------------------- overlays

  // One shared style for every floating surface a plugin puts on the page, so
  // a tooltip looks like the search dropdown rather than like a charting
  // library's idea of a tooltip.
  function surface(t) {
    return 'position:absolute;z-index:5;pointer-events:none;background:' + t['--bg'] +
      ';border:1px solid ' + t['--bd'] + ';border-radius:4px;box-shadow:0 6px 18px rgb(0 0 0 / 0.16)' +
      ';padding:6px 9px;font-family:Helvetica,Arial,sans-serif;font-size:12px;line-height:1.5' +
      ';color:' + t['--tx'] + ';white-space:nowrap;opacity:0;transition:opacity .08s';
  }
  const MONO = "'IBM Plex Mono',ui-monospace,monospace";

  function tooltipPlugin(spec, t, fmt) {
    let el, over;
    return {
      hooks: {
        init: (u) => {
          over = u.over;
          el = document.createElement('div');
          el.style.cssText = surface(t);
          over.appendChild(el);
          over.addEventListener('mouseleave', () => { el.style.opacity = '0'; });
        },
        setCursor: (u) => {
          const { idx, left, top } = u.cursor;
          if (idx == null || left < 0) { el.style.opacity = '0'; return; }
          const rows = [];
          for (let i = 1; i < u.series.length; i++) {
            const s = u.series[i];
            if (s.show === false || !s.label) continue;
            const v = u.data[i][idx];
            if (v == null) continue;
            rows.push('<div style="display:flex;gap:10px;align-items:baseline">' +
              '<span style="width:8px;height:8px;border-radius:2px;flex:none;background:' + (s._fill || s.stroke) + '"></span>' +
              '<span style="color:' + t['--tx2'] + '">' + s.label + '</span>' +
              '<span style="margin-left:auto;font-family:' + MONO + '">' + (s.value ? s.value(u, v, i, idx) : v) + '</span>' +
              '</div>');
          }
          if (!rows.length) { el.style.opacity = '0'; return; }
          const xv = u.data[0][idx];
          el.innerHTML = '<div style="color:' + t['--tx3'] + ';font-size:11px;letter-spacing:.04em;' +
            'text-transform:uppercase;margin-bottom:3px">' + (fmt.x(u, xv) || '') + '</div>' + rows.join('');
          el.style.opacity = '1';
          // flip before the box would leave the plot, so it never covers the
          // cursor or spills over the axis
          const w = el.offsetWidth, h = el.offsetHeight;
          const x = left + 14 + w > u.over.clientWidth ? left - w - 14 : left + 14;
          const y = Math.max(0, Math.min(u.over.clientHeight - h, top - h / 2));
          el.style.transform = 'translate(' + Math.round(x) + 'px,' + Math.round(y) + 'px)';
        }
      }
    };
  }

  // A value chip pinned to each axis under the cursor — the same shape as the
  // tooltip, one line, mono figures.
  function indicatorPlugin(spec, t, fmt) {
    let ex, ey;
    const chip = () => {
      const d = document.createElement('div');
      d.style.cssText = surface(t) + ';padding:1px 6px;font-family:' + MONO + ';font-size:11px;box-shadow:none;background:' + t['--p2'];
      return d;
    };
    return {
      hooks: {
        init: (u) => {
          ex = chip(); ey = chip();
          u.over.appendChild(ex); u.over.appendChild(ey);
          u.over.addEventListener('mouseleave', () => { ex.style.opacity = ey.style.opacity = '0'; });
        },
        setCursor: (u) => {
          const { idx, left, top } = u.cursor;
          if (idx == null || left < 0) { ex.style.opacity = ey.style.opacity = '0'; return; }
          ex.textContent = fmt.x(u, u.data[0][idx]);
          ex.style.opacity = '1';
          ex.style.transform = 'translate(' + Math.round(left - ex.offsetWidth / 2) + 'px,' + (u.over.clientHeight + 4) + 'px)';
          const yv = u.posToVal(top, u.series[1] ? u.series[1].scale : 'y');
          ey.textContent = fmt.y(u, yv);
          ey.style.opacity = '1';
          ey.style.transform = 'translate(' + (-ey.offsetWidth - 6) + 'px,' + Math.round(top - ey.offsetHeight / 2) + 'px)';
        }
      }
    };
  }

  // ------------------------------------------------------------ canvas marks

  // A shaded region or a rule at an x value, with its label along the top.
  // Three phases, because they belong at different depths: the tint goes under
  // the series (drawClear, after the wipe and before the data), the boundary
  // rules and the label go over it (draw) or a translucent area fill washes
  // the edges out.
  function annotationPlugin(list, t, accent) {
    const each = (u, phase) => {
      const c = u.ctx;
      const top = u.bbox.top, h = u.bbox.height;
      c.save();
      c.beginPath();
      c.rect(u.bbox.left, top, u.bbox.width, h);
      c.clip();
      list.forEach((a) => {
        const x1 = u.valToPos(a.x, 'x', true);
        const x2 = a.x2 != null ? u.valToPos(a.x2, 'x', true) : null;
        const tint = a.color || accent;
        if (phase === 'under') {
          if (x2 == null) return;
          c.fillStyle = a.fill || mix(t['--bg'], tint, 0.14);
          c.fillRect(x1, top, x2 - x1, h);
          return;
        }
        c.strokeStyle = tint;
        c.lineWidth = px(1);
        c.setLineDash([px(4), px(3)]);
        (x2 == null ? [x1] : [x1, x2]).forEach((x) => {
          c.beginPath();
          c.moveTo(x, top);
          c.lineTo(x, top + h);
          c.stroke();
        });
        c.setLineDash([]);
        if (!a.label) return;
        setFont(c, 13, '600');
        // uPlot leaves textAlign at 'center' from drawing its own axis labels,
        // so the text centred on x while the plate was laid out from it — the
        // plate appeared to sit off to the right. Never inherit canvas state.
        c.textAlign = 'left';
        c.textBaseline = 'top';
        const w = c.measureText(a.label).width;
        const padX = px(5), padY = px(3);
        const x = x2 == null ? x1 + padX * 2 : (x1 + x2) / 2 - w / 2;
        const y = top + px(4);
        // the plate is measured from the same text in the same units, so it
        // hugs the label instead of drifting off to one side
        c.fillStyle = t['--bg'];
        c.fillRect(x - padX, y - padY, w + padX * 2, px(13) + padY * 2);
        c.fillStyle = tint;
        c.fillText(a.label, x, y);
      });
      c.restore();
    };
    return { hooks: { drawClear: (u) => each(u, 'under'), draw: (u) => each(u, 'over') } };
  }

  // The value written over each bar. Only worth it on a chart with few bars,
  // so it is opt-in and skips a label that will not fit its own slot.
  function barLabelPlugin(t, fmtFor) {
    return {
      hooks: {
        draw: (u) => {
          const c = u.ctx;
          c.save();
          setFont(c, 13);
          c.textAlign = 'center';
          c.textBaseline = 'bottom';
          c.fillStyle = t['--tx2'];
          for (let i = 1; i < u.series.length; i++) {
            const s = u.series[i];
            if (s.show === false || !s._bars) continue;
            const f = fmtFor(s.scale);
            const xs = u.data[0], ys = u.data[i];
            const slot = xs.length > 1 ? Math.abs(u.valToPos(xs[1], 'x', true) - u.valToPos(xs[0], 'x', true)) : u.bbox.width;
            for (let j = 0; j < ys.length; j++) {
              if (ys[j] == null) continue;
              const txt = f(ys[j]);
              if (c.measureText(txt).width > slot) continue;
              c.fillText(txt, u.valToPos(xs[j], 'x', true) + (s._laneShift || 0), u.valToPos(ys[j], s.scale, true) - px(5));
            }
          }
          c.restore();
        }
      }
    };
  }

  // Per-point radius. uPlot sizes markers per series, so a bubble chart has to
  // draw its own points.
  function bubblePoints(sizes, color, t) {
    const max = sizes.reduce((m, v) => (v > m ? v : m), 0) || 1;
    return (u, sidx) => {
      const c = u.ctx;
      const xs = u.data[0], ys = u.data[sidx];
      c.save();
      c.fillStyle = color;
      c.globalAlpha = 0.45;
      c.strokeStyle = color;
      for (let i = 0; i < ys.length; i++) {
        if (ys[i] == null || sizes[i] == null) continue;
        const r = px(3) + px(17) * Math.sqrt(sizes[i] / max);
        c.beginPath();
        c.arc(u.valToPos(xs[i], 'x', true), u.valToPos(ys[i], u.series[sidx].scale, true), r, 0, 6.2832);
        c.fill();
        c.globalAlpha = 1;
        c.stroke();
        c.globalAlpha = 0.45;
      }
      c.restore();
      return null;
    };
  }

  // --------------------------------------------------------- drawn data forms

  // Each of these rewrites the spec into ordinary invisible series — so the
  // scales, axes, legend and zoom all keep working — and draws the real marks
  // in a draw hook.

  function ohlcPrep(spec) {
    const o = spec.ohlc || {};
    const mk = (label, data) => ({ label: label, data: arr(data).map(num), color: 'transparent', width: 0, points: false });
    return {
      series: [mk('high', o.high), mk('low', o.low), mk('open', o.open), mk('close', o.close)],
      extra: { kind: 'ohlc' }
    };
  }
  function ohlcDraw(spec, t) {
    // the theme already owns a "good" and a "bad" colour (the tip and error
    // callouts); a candlestick that invented its own pair would be the only
    // green and red on the page that do not track the theme
    const up = spec.up || t['--tiptx'];
    const down = spec.down || t['--errtx'];
    return {
      hooks: {
        draw: (u) => {
          const c = u.ctx;
          const xs = u.data[0], hi = u.data[1], lo = u.data[2], op = u.data[3], cl = u.data[4];
          const slot = xs.length > 1 ? Math.abs(u.valToPos(xs[1], 'x', true) - u.valToPos(xs[0], 'x', true)) : 20;
          const bw = Math.max(px(2), Math.min(px(18), slot * 0.6));
          c.save();
          for (let i = 0; i < xs.length; i++) {
            if (op[i] == null || cl[i] == null) continue;
            const x = u.valToPos(xs[i], 'x', true);
            const rising = cl[i] >= op[i];
            const col = rising ? up : down;
            c.strokeStyle = col;
            c.fillStyle = rising ? mix(t['--bg'], col, 0.35) : col;
            c.lineWidth = px(1);
            c.beginPath();
            c.moveTo(x, u.valToPos(hi[i], 'y', true));
            c.lineTo(x, u.valToPos(lo[i], 'y', true));
            c.stroke();
            const y1 = u.valToPos(op[i], 'y', true), y2 = u.valToPos(cl[i], 'y', true);
            const top = Math.min(y1, y2), h = Math.max(1, Math.abs(y2 - y1));
            c.fillRect(x - bw / 2, top, bw, h);
            c.strokeRect(x - bw / 2, top, bw, h);
          }
          c.restore();
        }
      }
    };
  }

  function boxPrep(spec) {
    const b = spec.box || {};
    const mk = (label, data) => ({ label: label, data: arr(data).map(num), color: 'transparent', width: 0, points: false });
    return {
      series: [mk('max', b.max), mk('q3', b.q3), mk('median', b.median), mk('q1', b.q1), mk('min', b.min)],
      extra: { kind: 'box' }
    };
  }
  function boxDraw(spec, t, accent) {
    return {
      hooks: {
        draw: (u) => {
          const c = u.ctx;
          const xs = u.data[0], mx = u.data[1], q3 = u.data[2], md = u.data[3], q1 = u.data[4], mn = u.data[5];
          const slot = xs.length > 1 ? Math.abs(u.valToPos(xs[1], 'x', true) - u.valToPos(xs[0], 'x', true)) : 40;
          const bw = Math.max(px(6), Math.min(px(34), slot * 0.5));
          const col = spec.color || accent;
          c.save();
          c.strokeStyle = col;
          c.lineWidth = px(1);
          for (let i = 0; i < xs.length; i++) {
            if (q1[i] == null || q3[i] == null) continue;
            const x = u.valToPos(xs[i], 'x', true);
            const p = (v) => u.valToPos(v, 'y', true);
            // whiskers, then the box over them, then the median rule
            [[mn[i], q1[i]], [q3[i], mx[i]]].forEach((seg) => {
              if (seg[0] == null || seg[1] == null) return;
              c.beginPath(); c.moveTo(x, p(seg[0])); c.lineTo(x, p(seg[1])); c.stroke();
              c.beginPath(); c.moveTo(x - bw / 4, p(seg[0])); c.lineTo(x + bw / 4, p(seg[0])); c.stroke();
            });
            const top = Math.min(p(q1[i]), p(q3[i]));
            const h = Math.max(1, Math.abs(p(q3[i]) - p(q1[i])));
            c.fillStyle = mix(t['--bg'], col, 0.16);
            c.fillRect(x - bw / 2, top, bw, h);
            c.strokeRect(x - bw / 2, top, bw, h);
            if (md[i] != null) {
              c.lineWidth = px(2);
              c.beginPath(); c.moveTo(x - bw / 2, p(md[i])); c.lineTo(x + bw / 2, p(md[i])); c.stroke();
              c.lineWidth = px(1);
            }
          }
          c.restore();
        }
      }
    };
  }

  // A row per series, each a run of coloured blocks — what state something was
  // in, over time. The y axis prints the row names, not numbers.
  function timelinePrep(spec) {
    const rows = arr(spec.series);
    return {
      series: rows.map((s, i) => ({
        label: s.label,
        data: arr(spec.x).map(() => rows.length - i),
        color: 'transparent',
        width: 0,
        points: false
      })),
      extra: { kind: 'timeline', states: rows.map((s) => arr(s.states || s.data)) }
    };
  }
  function timelineDraw(spec, t, palette, rows, states) {
    const map = spec.states || {};
    const colorFor = (v, i) => map[v] || palette[(String(v).charCodeAt(0) + i) % palette.length];
    return {
      hooks: {
        draw: (u) => {
          const c = u.ctx;
          const xs = u.data[0];
          const n = rows.length;
          const band = u.bbox.height / n;
          c.save();
          setFont(c, 13);
          c.textBaseline = 'middle';
          c.textAlign = 'center';
          const L = u.bbox.left, R = u.bbox.left + u.bbox.width;
          // a run with no sample after it still lasts exactly one step — it must
          // not stretch to the edge of the plot and imply a longer state
          const stepPx = xs.length > 1
            ? Math.abs(u.valToPos(xs[1], 'x', true) - u.valToPos(xs[0], 'x', true))
            : u.bbox.width;
          for (let r = 0; r < n; r++) {
            const y = u.bbox.top + band * r + band * 0.18;
            const h = band * 0.64;
            // adjacent cells in the same state are one run: the state changed
            // twice, not eight times, and labelling every cell says otherwise
            let i = 0;
            while (i < xs.length) {
              const v = states[r][i];
              if (v == null) { i++; continue; }
              let j = i;
              while (j + 1 < xs.length && states[r][j + 1] === v) j++;
              const x1 = Math.max(L, u.valToPos(xs[i], 'x', true));
              const x2 = Math.min(R, j + 1 < xs.length
                ? u.valToPos(xs[j + 1], 'x', true)
                : u.valToPos(xs[j], 'x', true) + stepPx);
              c.fillStyle = colorFor(v, r);
              c.fillRect(x1, y, Math.max(1, x2 - x1), h);
              const label = String(v);
              if (c.measureText(label).width + px(12) < x2 - x1) {
                c.fillStyle = t['--bg'];
                c.fillText(label, (x1 + x2) / 2, y + h / 2);
              }
              i = j + 1;
            }
          }
          c.restore();
        }
      }
    };
  }

  // Counts per bin per column: density where a scatter would be a smear.
  function heatmapPrep(spec) {
    const cols = arr(spec.columns);
    let lo = Infinity, hi = -Infinity;
    cols.forEach((c) => arr(c.bins).forEach((b) => { if (b < lo) lo = b; if (b > hi) hi = b; }));
    return {
      x: cols.map((c) => c.x),
      series: [{ label: spec.ylabel || 'bin', data: cols.map(() => null), color: 'transparent', width: 0, points: false }],
      scales: { y: { min: isFinite(lo) ? lo : 0, max: isFinite(hi) ? hi : 1 } },
      extra: { kind: 'heatmap', cols: cols }
    };
  }
  function heatmapDraw(spec, t, accent, cols) {
    const from = spec.rampFrom || t['--p1'];
    const to = spec.rampTo || accent;
    let peak = 0;
    cols.forEach((c) => arr(c.counts).forEach((n) => { if (n > peak) peak = n; }));
    return {
      hooks: {
        draw: (u) => {
          const c = u.ctx;
          const xs = u.data[0];
          const slot = xs.length > 1 ? Math.abs(u.valToPos(xs[1], 'x', true) - u.valToPos(xs[0], 'x', true)) : u.bbox.width;
          c.save();
          cols.forEach((col, i) => {
            const bins = arr(col.bins), counts = arr(col.counts);
            const x = u.valToPos(xs[i], 'x', true) - slot / 2;
            for (let b = 0; b < bins.length; b++) {
              if (!counts[b]) continue;
              const y1 = u.valToPos(bins[b], 'y', true);
              const y2 = b + 1 < bins.length ? u.valToPos(bins[b + 1], 'y', true) : y1 - (u.bbox.height / bins.length);
              c.fillStyle = mix(from, to, clamp01(counts[b] / peak));
              c.fillRect(x, Math.min(y1, y2), Math.max(1, slot), Math.max(1, Math.abs(y2 - y1)));
            }
          });
          c.restore();
        }
      }
    };
  }

  // A value plus a direction: an arrow per reading, rotated.
  function arrowDraw(spec, t, palette) {
    return {
      hooks: {
        draw: (u) => {
          const c = u.ctx;
          const xs = u.data[0];
          c.save();
          for (let s = 1; s < u.series.length; s++) {
            const ang = (u.series[s]._angles || []);
            if (!ang.length) continue;
            const ys = u.data[s];
            c.strokeStyle = c.fillStyle = u.series[s].stroke;
            c.lineWidth = px(1.5);
            for (let i = 0; i < ys.length; i++) {
              if (ys[i] == null || ang[i] == null) continue;
              const x = u.valToPos(xs[i], 'x', true);
              const y = u.valToPos(ys[i], u.series[s].scale, true);
              const a = (ang[i] - 90) * Math.PI / 180;
              const len = px(9);
              c.save();
              c.translate(x, y);
              c.rotate(a);
              c.beginPath(); c.moveTo(-len, 0); c.lineTo(len, 0); c.stroke();
              c.beginPath(); c.moveTo(len, 0); c.lineTo(len - px(5), -px(3.5)); c.lineTo(len - px(5), px(3.5)); c.closePath(); c.fill();
              c.restore();
            }
          }
          c.restore();
        }
      }
    };
  }

  // ------------------------------------------------------------------- api

  L.chartExtras = {
    // which drawn form, if any, this spec is
    form(spec) {
      if (spec.ohlc) return 'ohlc';
      if (spec.box) return 'box';
      if (spec.columns) return 'heatmap';
      if (String(spec.type || '').toLowerCase() === 'timeline') return 'timeline';
      return null;
    },
    // rewrite a drawn form into ordinary invisible series; core then builds
    // scales, axes and legend from it as usual
    preprocess(spec) {
      const f = this.form(spec);
      if (!f) return spec;
      const out = Object.assign({}, spec);
      const p = f === 'ohlc' ? ohlcPrep(spec) : f === 'box' ? boxPrep(spec)
        : f === 'heatmap' ? heatmapPrep(spec) : timelinePrep(spec);
      if (p.x) out.x = p.x;
      out.series = p.series;
      out.type = 'line';
      out.stack = false;
      if (p.scales) out.scales = Object.assign({}, spec.scales, p.scales);
      out.__extra = p.extra;
      return out;
    },
    // add the plugins the (possibly rewritten) spec asks for
    augment(ctx) {
      const { spec, orig, opts, t, palette, accent, fmt, kinds } = ctx;
      const plugins = opts.plugins || (opts.plugins = []);
      const ex = spec.__extra;

      if (ex) {
        // a drawn form's series are invisible scaffolding that carry the scale;
        // listing them as "high / low / open / close — all dashes" is noise
        if (ex.kind !== 'timeline') opts.legend = { show: false };
        if (ex.kind === 'ohlc') plugins.push(ohlcDraw(orig, t));
        else if (ex.kind === 'box') plugins.push(boxDraw(orig, t, accent));
        else if (ex.kind === 'heatmap') plugins.push(heatmapDraw(orig, t, accent, ex.cols));
        else if (ex.kind === 'timeline') {
          plugins.push(timelineDraw(orig, t, palette, orig.series || [], ex.states));
          // the y axis is a list of rows, so it prints their names
          const rows = (orig.series || []).map((s) => s.label);
          const xax = opts.axes[0];
          if (xax) xax.incrs = [1, 2, 5, 10, 25, 50, 100, 250, 500, 1000];
          // a timeline cell runs from its own sample to the next one, so N
          // samples need N cells while the scale only spans N-1 of them — the
          // last sample would have nowhere to draw. One extra step of range
          // gives it a full cell; the clamp in the renderer is then just a
          // guard rather than the thing holding the last cell up.
          const tx = orig.x || [];
          if (tx.length > 1) {
            const tstep = Math.abs(tx[1] - tx[0]);
            opts.scales.x = Object.assign({}, opts.scales.x, {
              range: (u, mn, mx) => [mn, mx + tstep]
            });
          }
          const ax = opts.axes[1];
          if (ax) {
            ax.values = (u, sp) => sp.map((v) => rows[rows.length - v] || '');
            ax.size = 90;
            ax.grid = { show: false };
          }
          opts.legend = { show: false };
        }
      }

      // bubbles: per-point radius, drawn by the series itself
      (spec.series || []).forEach((s, i) => {
        if (!s.size || !opts.series[i + 1]) return;
        const c = opts.series[i + 1].stroke;
        opts.series[i + 1].points = { show: bubblePoints(arr(s.size), c, t) };
      });
      // arrows carry their angles on the series object for the draw hook
      let anyArrow = false;
      (spec.series || []).forEach((s, i) => {
        if (!s.angle || !opts.series[i + 1]) return;
        opts.series[i + 1]._angles = arr(s.angle);
        opts.series[i + 1].points = { show: false };
        anyArrow = true;
      });
      if (anyArrow) plugins.push(arrowDraw(spec, t, palette));

      if (spec.annotations && spec.annotations.length) plugins.push(annotationPlugin(spec.annotations, t, accent));
      if (spec.labels) {
        (kinds || []).forEach((k, i) => { if (k === 'bars' && opts.series[i + 1]) opts.series[i + 1]._bars = true; });
        plugins.push(barLabelPlugin(t, fmt.for));
      }
      if (spec.tooltip) {
        plugins.push(tooltipPlugin(spec, t, fmt));
        // the tooltip replaces the live legend; keeping both is two readouts
        if (spec.legend !== true) opts.legend = { show: false };
      }
      if (spec.axisIndicators) plugins.push(indicatorPlugin(spec, t, fmt));
      return opts;
    }
  };

  if (L.host && L.host.runModules) L.host.runModules();
})();
