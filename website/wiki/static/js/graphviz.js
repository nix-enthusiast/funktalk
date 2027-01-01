// graphviz — DOT diagrams via viz-js, with theme tokens substituted.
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
    name: 'graphviz',
    methods: {
      renderGraphs(force) {
        const r = this.rootRef.current;
        if (!r || !window.Viz) return;
        const dark = this.effectiveTheme() === 'dark';
        const t = this.themeTokens(dark);
        // Graphviz parses only #rrggbb; --a may be a color-mix()/oklab in dark
        // mode, so round-trip it through a 1px canvas to get concrete hex
        const accent = this.toHex(getComputedStyle(r).getPropertyValue('--a').trim() || '#2b5db8');
        const key = (dark ? 'd' : 'l') + accent;
        if (!this.vizP) this.vizP = window.Viz.instance();
        this.vizP.then((viz) => {
          r.querySelectorAll('[data-dot]').forEach((pre) => {
            const id = pre.getAttribute('data-dot');
            const target = r.querySelector('[data-dot-target="' + id + '"]');
            if (!target || (!force && target.getAttribute('data-rendered') === key)) return;
            // Theme tokens in DOT. Any literal colour an author writes is left
            // untouched, so a diagram can opt out of theming entirely.
            const vars = {
              ACC: accent, PANEL: t['--p1'], LINE: t['--bd'],
              TX3: t['--tx3'], TX: t['--tx'], BG: t['--bg'],
              WARN: t['--warntx'], TIP: t['--tiptx']
            };
            // $ACC or ${ACC}. The $ is REQUIRED: an optional one matched bare
            // words, so a node literally named TX or BG was rewritten.
            const src = pre.textContent.replace(/\$\{?(PANEL|ACC|LINE|TX3|TX|BG|WARN|TIP)\}?/g,
              (m, k) => vars[k] || m);
            try {
              const svg = viz.renderSVGElement(src, { engine: pre.getAttribute('data-engine') || 'dot' });
              svg.style.maxWidth = '100%';
              svg.style.height = 'auto';
              target.textContent = '';
              target.appendChild(svg);
              target.setAttribute('data-rendered', key);
            } catch (err) {
              target.textContent = 'Diagram failed to render.';
            }
          });
        }).catch(() => {});
      }
    },
    render: function () {
    this.renderGraphs();
    }
  });
})();
