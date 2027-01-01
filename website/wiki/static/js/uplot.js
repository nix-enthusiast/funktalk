// uplot — charts: series palette, axis sizing, live legend.
// Contract in js/README.md: methods mix onto the page component and render()
// runs on every pass, so each module guards its own work.
(function () {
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
      renderCharts(force) {
        const r = this.rootRef.current;
        if (!r || !window.uPlot) return;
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
              if (!now || Math.abs(now - last) < 2) return;
              last = now;
              cancelAnimationFrame(target.__chartRaf);
              target.__chartRaf = requestAnimationFrame(() => this.renderCharts());
            });
            ro.observe(target);
          }
          target.style.width = '100%';
          const w = Math.max(240, Math.round(target.clientWidth || 0));
          const stamp = key + ':' + w;
          if (!force && target.getAttribute('data-rendered') === stamp) return;
          let spec;
          try { spec = JSON.parse(pre.textContent); } catch (err) {
            target.textContent = 'Chart data is not valid JSON.';
            return;
          }
          const palette = spec.colors && spec.colors.length ? spec.colors : this.seriesPalette(accent, dark);
          const data = [spec.x].concat(spec.series.map((s2) => s2.data));
          const FONT = '12px Helvetica, Arial, sans-serif';
          // compact tick labels: 10000 -> 10k, 1000000 -> 1M
          const compact = (v) => {
            const n2 = Math.abs(v);
            if (n2 >= 1e9) return (v / 1e9) + 'B';
            if (n2 >= 1e6) return (v / 1e6) + 'M';
            if (n2 >= 1e3) return (v / 1e3) + 'k';
            return String(v);
          };
          const fmt = (u, splits) => splits.map((v) => (v == null ? null : compact(v)));
          // uPlot's default 50px gutter clips wide labels, so size the y axis from
          // the widest tick the data can produce
          const probe = document.createElement('canvas').getContext('2d');
          probe.font = FONT;
          const widest = spec.series.reduce((w2, s2) => s2.data.reduce((w3, v) => {
            const t2 = v == null ? 0 : probe.measureText(compact(v)).width;
            return t2 > w3 ? t2 : w3;
          }, w2), 0);
          const axis = {
            stroke: t['--tx3'],
            grid: { stroke: t['--bd'], width: 1 },
            ticks: { stroke: t['--bd'], width: 1 },
            font: FONT,
            values: fmt
          };
          const opts = {
            width: w,
            height: Math.round(Math.min(320, Math.max(220, w * 0.42))),
            title: spec.title || undefined,
            // live legend: the value readout that follows the cursor
            cursor: { y: true },
            legend: { live: true },
            scales: {
              x: Object.assign({ time: false }, spec.logX ? { distr: 3 } : {}),
              y: spec.logY ? { distr: 3 } : {}
            },
            axes: [
              Object.assign({ label: spec.xlabel }, axis),
              Object.assign({ label: spec.ylabel, size: Math.ceil(widest) + 18 }, axis)
            ],
            series: [{ label: spec.xlabel || 'x' }].concat(spec.series.map((s2, i) => {
              const c = s2.color || palette[i % palette.length];
              return {
                label: s2.label,
                stroke: c,
                width: 2,
                points: { show: true, size: 5, stroke: c, fill: t['--bg'] }
              };
            }))
          };
          target.textContent = '';
          try {
            new window.uPlot(opts, data, target);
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
