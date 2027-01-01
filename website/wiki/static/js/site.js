// site — the vanilla host. In the prototype the page component plays this
// role; in the Zola build there is no component, so this file provides the
// same `this` the modules expect (rootRef, state, setState, effectiveTheme,
// themeTokens, toHex, copyText) and runs their render passes.
(function () {
  const LIGHT = {
    '--bg': '#ffffff', '--p1': '#f6f7f8', '--p2': '#f0f1f3',
    '--tx': '#1c1d1f', '--tx2': '#4a4d52', '--tx3': '#72767d', '--bd': '#e2e4e7',
    '--hdr': 'rgba(255,255,255,0.94)', '--sh': 'rgba(20,21,23,0.14)',
    '--accbg': 'color-mix(in oklab, var(--a) 10%, white)', '--accbg2': 'color-mix(in oklab, var(--a) 16%, white)',
    '--accbd': 'color-mix(in oklab, var(--a) 28%, white)', '--acctx': 'color-mix(in oklab, var(--a) 78%, black)',
    '--notebg': 'color-mix(in oklab, var(--a) 3%, white)', '--errtx': '#b3261e',
    '--warnhd': '#fbf1e2', '--warnbd': '#ecdcc2', '--warntx': '#8a5a1f', '--warnbg': '#fdfaf5',
    '--tiphd': '#e6f1ec', '--tipbd': '#cadfd5', '--tiptx': '#1f6f5c', '--tipbg': '#f7fbf9'
  };
  const DARK = {
    '--bg': '#17181a', '--p1': '#1f2124', '--p2': '#282c31',
    '--tx': '#e7e8ea', '--tx2': '#c2c6ca', '--tx3': '#93989e', '--bd': '#33373c',
    '--hdr': 'rgba(23,24,26,0.94)', '--sh': 'rgba(0,0,0,0.55)',
    '--accbg': 'color-mix(in oklab, var(--a) 16%, #17181a)', '--accbg2': 'color-mix(in oklab, var(--a) 23%, #17181a)',
    '--accbd': 'color-mix(in oklab, var(--a) 36%, #17181a)', '--acctx': 'color-mix(in oklab, var(--a) 80%, white)',
    '--notebg': 'color-mix(in oklab, var(--a) 5%, #17181a)', '--errtx': '#f0857c',
    '--warnhd': '#2d2513', '--warnbd': '#4b3d1e', '--warntx': '#e0b877', '--warnbg': '#211b10',
    '--tiphd': '#16281f', '--tipbd': '#28452f', '--tiptx': '#88c9a9', '--tipbg': '#131c17'
  };

  function overlay(html) {
    const el = document.createElement('div');
    el.innerHTML = html;
    // hold the node: appendChild moves it out of el, so reading
    // el.firstElementChild afterwards returns null
    const node = el.firstElementChild;
    document.body.appendChild(node);
    return node;
  }

  const zoom = overlay('<div class="lightbox" hidden><div data-zoom-view></div>' +
    '<button type="button" data-zoom-close aria-label="Close"><span class="material-symbols-outlined">close</span></button></div>');
  const card = overlay('<a class="hovercard" hidden><div data-card-image hidden></div>' +
    '<div class="hovercard-body"><div data-card-title></div><div data-card-trail></div>' +
    '<div data-card-summary></div></div></a>');
  card.setAttribute('data-card', '1');

  const host = {
    rootRef: { current: document.documentElement },
    zoomRef: { current: zoom.querySelector('[data-zoom-view]') },
    cardRef: { current: card },
    cardImgRef: { current: card.querySelector('[data-card-image]') },
    cardSumRef: { current: card.querySelector('[data-card-summary]') },
    props: { siteName: (document.querySelector('.wordmark') || {}).textContent || 'Wiki' },
    state: { page: location.pathname, theme: localStorage.getItem('funktalk-theme') || 'auto',
             accent: localStorage.getItem('funktalk-accent') || '#8d1638', zoom: null, card: null },

    setState(patch, cb) {
      Object.assign(this.state, patch);
      this.paintOverlays();
      this.runModules();
      if (cb) cb();
    },

    effectiveTheme() {
      if (this.state.theme === 'auto') {
        return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
      }
      return this.state.theme;
    },

    themeTokens(dark) {
      const d = dark === undefined ? this.effectiveTheme() === 'dark' : dark;
      return Object.assign({}, d ? DARK : LIGHT);
    },

    applyTheme() {
      const dark = this.effectiveTheme() === 'dark';
      const typed = (this.state.accent || '').trim();
      const accent = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.test(typed) ? typed : '#8d1638';
      const t = this.themeTokens(dark);
      t['--a'] = dark ? 'color-mix(in oklab, ' + accent + ' 50%, white)' : accent;
      Object.keys(t).forEach((k) => document.documentElement.style.setProperty(k, t[k]));
      // --aink is the ink for anything painted ON the accent (.btn-primary).
      // Derived, never authored: --a is read back resolved (dark mode mixes it
      // through color-mix, so only the rasterised value is real) and the
      // higher-contrast of black/white wins.
      document.documentElement.style.setProperty('--aink', this.inkOn(this.toHex(getComputedStyle(document.documentElement).getPropertyValue('--a').trim())));
      document.documentElement.dataset.theme = dark ? 'dark' : 'light';
      document.documentElement.style.colorScheme = dark ? 'dark' : 'light';
    },

    // WCAG relative luminance, then the better of the two allowed inks.
    // Contrast against black is (L + 0.05) / 0.05; against white it is
    // 1.05 / (L + 0.05) — so the comparison is a single expression.
    inkOn(hex) {
      const h = String(hex || '').replace('#', '');
      const s = h.length === 3 ? h[0] + h[0] + h[1] + h[1] + h[2] + h[2] : h;
      if (!/^[0-9a-f]{6}$/i.test(s)) return '#fff';
      const lin = (v) => {
        const c = v / 255;
        return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
      };
      const L = 0.2126 * lin(parseInt(s.slice(0, 2), 16)) +
                0.7152 * lin(parseInt(s.slice(2, 4), 16)) +
                0.0722 * lin(parseInt(s.slice(4, 6), 16));
      return (L + 0.05) / 0.05 >= 1.05 / (L + 0.05) ? '#000' : '#fff';
    },

    // Resolve any CSS colour to #rrggbb for consumers that only parse hex
    // (Graphviz, canvas charts).
    //
    // Rasterising through a 1px canvas is the ONLY reliable route: computed
    // style does not convert modern syntax (a color-mix() comes back as
    // oklab(...), whose numbers are not RGB and must never be read as such),
    // while fillRect + getImageData gives real converted pixels.
    //
    // fillStyle keeps its previous value when handed something invalid, so a
    // sentinel is used to tell "invalid" from "genuinely black".
    toHex(color) {
      const fallback = '#8d1638';
      if (!color) return fallback;
      if (/^#[0-9a-f]{6}$/i.test(color)) return color;
      if (/^#[0-9a-f]{3}$/i.test(color)) {
        return '#' + color.slice(1).split('').map((c) => c + c).join('');
      }
      try {
        if (!this.hexCanvas) {
          const cv = document.createElement('canvas');
          cv.width = cv.height = 1;
          this.hexCanvas = cv.getContext('2d', { willReadFrequently: true });
        }
        const cx = this.hexCanvas;
        cx.fillStyle = '#ff00ff';
        cx.fillStyle = color;
        if (cx.fillStyle === '#ff00ff' && !/magenta|#f0f|255,\s*0,\s*255/i.test(color)) return fallback;
        cx.clearRect(0, 0, 1, 1);
        cx.fillRect(0, 0, 1, 1);
        const d = cx.getImageData(0, 0, 1, 1).data;
        return '#' + [d[0], d[1], d[2]].map((v) => v.toString(16).padStart(2, '0')).join('');
      } catch (err) { return fallback; }
    },

    flash(target, label) {
      const b = target && target.nodeType === 1 ? target : (target && (target.currentTarget || target.target));
      if (!b || b.tagName !== 'BUTTON') return;
      const was = b.textContent;
      b.textContent = label;
      setTimeout(() => { b.textContent = was; }, 1100);
    },

    copyText(text, target, label) {
      if (navigator.clipboard) navigator.clipboard.writeText(text).catch(() => {});
      this.flash(target, label || 'Copied');
    },

    // the template did this in the prototype; here the host paints the layers
    paintOverlays() {
      zoom.hidden = !this.state.zoom;
      const c = this.state.card;
      // cardClosing drives the fade-out; the node must stay in the DOM for
      // the animation to run, so only clear it once the card is really gone
      card.classList.toggle('is-closing', !!this.state.cardClosing);
      card.hidden = !c;
      if (!c) return;
      card.href = c.href || '#';
      card.style.left = c.x || '0px';
      card.querySelector('[data-card-title]').textContent = c.title || '';
      card.querySelector('[data-card-trail]').textContent = c.trail || '';
      card.querySelector('[data-card-summary]').textContent = c.summary || '';
      this.cardImgRef.current.hidden = !c.image;
    },

    // Page metadata for modules. The Zola templates emit it per link target
    // as <script type="application/json" id="page-meta"> (front matter:
    // title, extra.summary, extra.preview_card_image); missing entries mean
    // no hover card, which is the right default for stubs.
    // metaEntry is the raw row; pageMeta adds the hover card's own rule that
    // a card needs a summary. The search suggestions want the image whether or
    // not a summary exists, so they ask for the row.
    metaEntry(href) {
      if (!this.metaMap) {
        const el = document.getElementById('page-meta');
        try { this.metaMap = el ? JSON.parse(el.textContent) : {}; } catch (err) { this.metaMap = {}; }
      }
      // keys are absolute permalinks; links on the page are pathnames, so
      // index both ways once and look up by normalised path
      if (!this.metaByPath) {
        this.metaByPath = {};
        Object.keys(this.metaMap).forEach((k) => {
          let p = k;
          try { p = new URL(k, location.href).pathname; } catch (err) {}
          this.metaByPath[p.replace(/\/+$/, '') || '/'] = this.metaMap[k];
        });
      }
      let path = href;
      try { path = new URL(href, location.href).pathname; } catch (err) {}
      if (path.charAt(0) !== '/') path = '/' + path;
      const m = this.metaByPath[path.replace(/\/+$/, '') || '/'];
      if (!m) return null;
      return { id: href, href: href, title: m.title || href, trail: m.trail || '', summary: m.summary || '', image: m.image || '' };
    },

    pageMeta(href) {
      const m = this.metaEntry(href);
      return m && m.summary ? m : null;
    },

    // Graphviz SVGs and uPlot canvases bake --a into their output, so they can
    // only redraw AFTER applyTheme has written the variables — and one frame
    // later, because a just-set custom property is not resolved by
    // getComputedStyle in the same task. Coalesced, so dragging the colour
    // input does not queue one full diagram render per input event.
    repaintThemed() {
      if (this.themeRaf) cancelAnimationFrame(this.themeRaf);
      clearTimeout(this.themeTimer);
      this.themeTimer = setTimeout(() => {
        this.themeRaf = requestAnimationFrame(() => {
          this.themeRaf = 0;
          try { if (this.renderGraphs) this.renderGraphs(true); } catch (err) {}
          try { if (this.renderCharts) this.renderCharts(true); } catch (err) {}
        });
      }, 120);
    },

    runModules() {
      const mods = (window.FunkTalk && window.FunkTalk.modules) || [];
      // methods are mixed onto the host once per module. The count guard keeps
      // this cheap on later passes while still picking up a module that
      // registers late (libs.js can pull one in after the first pass).
      if (this.mixedCount !== mods.length) {
        mods.forEach((m) => { if (m.methods && !m.mixed) { Object.assign(this, m.methods); m.mixed = true; } });
        this.mixedCount = mods.length;
      }
      mods.forEach((m) => {
        try { m.render && m.render.call(this); } catch (err) {
          console.warn('module ' + m.name + ' failed: ' + ((err && err.message) || err));
        }
      });
    }
  };

  window.FunkTalk.host = host;

  document.addEventListener('click', (e) => {
    if (host.onBlockClick) host.onBlockClick(e);
    if (e.target.closest('[data-zoom-close]') || e.target === zoom) host.setState({ zoom: null });
    const top = e.target.closest('[data-top]');
    if (top) {
      e.preventDefault();
      const still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      window.scrollTo({ top: 0, behavior: still ? 'auto' : 'smooth' });
    }
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && host.state.zoom) host.setState({ zoom: null });
  });
  host.pointer = { x: 0, y: 0 };
  document.addEventListener('mousemove', (e) => {
    host.pointer.x = e.clientX;
    host.pointer.y = e.clientY;
  }, { passive: true });

  host.applyTheme();
  host.runModules();
  // No polling for late CDN libraries: js/libs.js owns every one of them and
  // calls back into runModules() as each arrives, so a timer here only re-ran
  // the whole pipeline on no new information. If a library is ever loaded by
  // some path that does NOT go through libs.js, that path has to repaint.
  let rz;
  window.addEventListener('resize', () => {
    clearTimeout(rz);
    rz = setTimeout(() => host.runModules(), 150);
  });
})();
