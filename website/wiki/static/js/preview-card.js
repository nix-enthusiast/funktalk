// preview-card — link hover cards.
// Contract in js/README.md: methods mix onto the page component and render()
// runs on every pass, so each module guards its own work.
(function () {
  window.FunkTalk = window.FunkTalk || { modules: [] };
  // registered by name, so a double script load replaces rather than duplicates
  window.FunkTalk.add = window.FunkTalk.add || function (m) {
    const at = window.FunkTalk.modules.findIndex((x) => x.name === m.name);
    if (at < 0) window.FunkTalk.modules.push(m); else window.FunkTalk.modules[at] = m;
  };
  // Which family a media URL belongs to. 'svg' is fitted rather than cropped,
  // since a vector mark is usually the whole picture; 'anim' may carry frames,
  // so it is painted as-is and never redrawn through a canvas. Shared with
  // js/image.js — first module to load defines it.
  window.FunkTalk.mediaKind = window.FunkTalk.mediaKind || function (src) {
    const s = String(src || '');
    if (/^data:image\/svg/i.test(s)) return 'svg';
    const e = (s.split(/[?#]/)[0].match(/\.([a-z0-9]+)$/i) || ['', ''])[1].toLowerCase();
    if (e === 'svg' || e === 'svgz') return 'svg';
    if (e === 'gif' || e === 'webp' || e === 'avif' || e === 'apng') return 'anim';
    return 'raster';
  };
  window.FunkTalk.add({
    name: 'preview-card',
    methods: {
      // Page data comes from the host: the prototype resolves it from its
      // registries, the Zola build from front matter. The module stays
      // host-agnostic and never touches page constants.
      cardMeta(id) {
        return this.pageMeta ? this.pageMeta(id) : null;
      },
      cardOpen(a) {
        // the card is itself an internal link; hovering it must not re-anchor
        if (a.hasAttribute('data-card') || (a.closest && a.closest('[data-card]'))) return;
        let u = null;
        try { u = new URL(a.getAttribute('href') || '', location.href); } catch (err) { return; }
        if (u.origin !== location.origin || !u.pathname) return;
        const meta = this.cardMeta(u.pathname);
        if (!meta) return;
        // no card for the page you are already on
        if (u.pathname.replace(/\/+$/, '') === location.pathname.replace(/\/+$/, '')) return;
        clearTimeout(this.cardCloseT);
        clearTimeout(this.cardOpenT);
        this.cardOpenT = setTimeout(() => {
          // a throw in here escapes the module runner's try/catch
          try {
            const r = a.getBoundingClientRect();
            const x = Math.max(10, Math.min(r.left, window.innerWidth - 330));
            this.cardAnchor = { top: r.top, bottom: r.bottom };
            this.cardLink = a;
            this.setState({ card: Object.assign({ x: Math.round(x) + 'px' }, meta), cardClosing: false },
              () => requestAnimationFrame(() => this.placeCard()));
          } catch (err) {
            console.warn('preview-card failed: ' + ((err && err.message) || err));
          }
        }, 320);
      },
      placeCard() {
        this.trimSummary();
        const el = this.cardRef.current || document.querySelector('[data-card]');
        const a = this.cardAnchor;
        if (!el || !a) return;
        const h = el.getBoundingClientRect().height;
        const below = a.bottom + 8 + h <= window.innerHeight - 10;
        const y = below
          ? a.bottom + 8
          : Math.max(10, Math.min(a.top - h - 8, window.innerHeight - h - 10));
        el.style.top = Math.round(y) + 'px';
      },
      trimSummary() {
        const el = this.cardSumRef.current || document.querySelector('[data-card] [data-card-summary]');
        const full = this.state.card && this.state.card.summary;
        if (!el || !full) return;
        const line = parseFloat(getComputedStyle(el).lineHeight) || 21;
        const max = Math.round(line * 6);
        el.style.maxHeight = '';
        el.textContent = full;
        if (el.scrollHeight <= max) return;
        const words = full.split(' ');
        let lo = 1;
        let hi = words.length;
        while (lo < hi) {
          const mid = Math.ceil((lo + hi) / 2);
          el.textContent = words.slice(0, mid).join(' ') + '\u2026';
          if (el.scrollHeight <= max) lo = mid; else hi = mid - 1;
        }
        el.textContent = words.slice(0, lo).join(' ').replace(/[,;:.\u2014-]+$/, '') + '\u2026';
      },
      pointerOnCard() {
        const p = this.pointer;
        if (!p) return false;
        const pad = 12; // covers the gap between the link and the card
        const hit = (el) => {
          if (!el) return false;
          const r = el.getBoundingClientRect();
          return p.x >= r.left - pad && p.x <= r.right + pad && p.y >= r.top - pad && p.y <= r.bottom + pad;
        };
        return hit(this.cardLink) || hit(this.cardRef.current || document.querySelector('[data-card]'));
      },
      cardClose() {
        clearTimeout(this.cardOpenT);
        clearTimeout(this.cardCloseT);
        this.cardCloseT = setTimeout(() => {
          if (!this.state.card) return;
          // a mouseleave can fire while crossing the gap or between the card's own
          // children; only close if the pointer is genuinely away from both
          if (this.pointerOnCard()) { this.cardCloseT = setTimeout(() => this.cardClose(), 200); return; }
          this.setState({ cardClosing: true });
          this.cardExitT = setTimeout(() => {
            if (this.pointerOnCard()) { this.setState({ cardClosing: false }); return; }
            this.setState({ card: null, cardClosing: false });
          }, 150);
        }, 180);
      },
      cardHold() {
        clearTimeout(this.cardCloseT);
        clearTimeout(this.cardExitT);
        if (this.state.cardClosing) this.setState({ cardClosing: false });
      },
      bindCards() {
        const r = this.rootRef.current;
        if (!r) return;
        // @/ links resolve to full permalinks under base_url, so match by
        // resolved origin rather than by the href's leading character
        r.querySelectorAll('article a[href], .entry-index a[href], a.card[href], a.btn[href]').forEach((a) => {
          // never inside the rails, their flyouts, the drawer or the spotlight:
          // a card there would cover the list the pointer is using
          if (a.closest('.entries, .toc, .rail-pop, .entry-children, .drawer, .spotlight, .site-header')) return;
          let u = null;
          try { u = new URL(a.getAttribute('href'), location.href); } catch (err) { return; }
          if (u.origin !== location.origin) return;
          if (a.getAttribute('data-card-bound')) return;
          if (a.hasAttribute('data-card')) return;
          a.setAttribute('data-card-bound', '1');
          a.addEventListener('mouseenter', () => this.cardOpen(a));
          a.addEventListener('mouseleave', () => this.cardClose());
        });
      },
      paintCardImage() {
        const el = this.cardImgRef.current || document.querySelector('[data-card-image]');
        const want = this.state.card && this.state.card.image;
        if (!el) {
          // the ref hole may not have populated on the render that mounted the
          // card; try once more on the next frame
          if (want && !this.imgRetry) {
            this.imgRetry = requestAnimationFrame(() => { this.imgRetry = 0; this.paintCardImage(); });
          }
          return;
        }
        if (!want) { el.style.backgroundImage = 'none'; return; }
        // A card image is any still or animated format the browser renders:
        // PNG/JPEG, GIF, WebP, AVIF and SVG. Only the fit differs — a photo
        // fills the strip, a vector is fitted inside it, because cropping a
        // diagram or a mark to a 320x128 band usually destroys it.
        const kind = window.FunkTalk.mediaKind(want);
        const paint = () => {
          el.setAttribute('data-kind', kind);
          el.style.backgroundImage = 'url("' + want + '")';
          el.style.backgroundSize = kind === 'svg' ? 'contain' : 'cover';
          el.style.backgroundRepeat = 'no-repeat';
          el.style.backgroundPosition = 'center';
          el.style.height = '128px';
          el.style.display = '';
        };
        if (el.getAttribute('data-src') === want) {
          // already loaded once; closing blanked the paint, so restore it
          if (el.style.backgroundImage === 'none' || !el.style.backgroundImage) paint();
          return;
        }
        el.setAttribute('data-src', want);
        // preload, so the card is only measured once the image's height is real
        // and a missing file collapses the strip instead of leaving a blank band
        const img = new Image();
        img.decoding = 'async';
        img.onload = () => {
          if (!this.state.card || this.state.card.image !== want) return;
          paint();
          requestAnimationFrame(() => this.placeCard());
        };
        img.onerror = () => {
          if (!this.state.card || this.state.card.image !== want) return;
          el.style.display = 'none';
          requestAnimationFrame(() => this.placeCard());
        };
        img.src = want;
      }
    },
    render: function () {
    this.bindCards();
    this.paintCardImage();
    if (this.state.card) this.placeCard();
    }
  });
})();
