// search — queries Zola's own elasticlunr index (build_search_index +
// index_format = "elasticlunr_json"). No page list is kept in JS any more.
(function () {
  window.FunkTalk.add({
    name: 'search',
    methods: {
      // elasticlunr, loaded on first search rather than on page load.
      // Deliberately does NOT require window.FunkTalk.ensure to exist: libs.js
      // defines it and is the last script on the page, while this can run on
      // the first render pass. Falling through to a bare Promise.resolve() (as
      // this used to) leaves window.elasticlunr undefined and throws.
      lunrReady() {
        if (window.elasticlunr) return Promise.resolve();
        const L = window.FunkTalk || {};
        if (L.ensure) return L.ensure('lunr');
        const src = L.libs && L.libs.lunr;
        if (!src) return Promise.reject(new Error('no elasticlunr url in window.FunkTalk.libs'));
        return new Promise((res, rej) => {
          const el = document.createElement('script');
          el.src = src;
          el.async = true;
          el.onload = res;
          el.onerror = () => rej(new Error('failed to load ' + src));
          document.head.appendChild(el);
        });
      },
      loadIndex() {
        if (this.idxP) return this.idxP;
        const url = (window.FunkTalk && window.FunkTalk.searchIndex) || '/search_index.en.json';
        this.idxP = Promise.all([
          this.lunrReady(),
          fetch(url).then((r) => {
            if (!r.ok) throw new Error('search index ' + url + ' -> ' + r.status);
            return r.json();
          }),
        ]).then((out) => {
          const raw = out[1];
          const idx = window.elasticlunr.Index.load(raw);
          return { idx: idx, docs: raw.documentStore.docs };
        }).catch((err) => {
          // never cache a rejection: it would make every later search fail
          // silently for the rest of the page's life
          this.idxP = null;
          throw err;
        });
        return this.idxP;
      },
      // the results page and the overlay share one URL shape, taken from the
      // The trail is one line of prose in both the results cards and the
      // overlay, and BOTH clamp it in CSS (one line, ellipsis) — so the width
      // decides where it ends, not this budget. 300 chars is only a ceiling on
      // how much text travels; it is cut at the last space, never mid-word.
      searchTrail(body) {
        const plain = document.createElement('textarea');       // the index has &gt; for >
        plain.innerHTML = body || '';
        const s = plain.value.replace(/\s+/g, ' ').trim();
        if (s.length <= 300) return s;
        const cut = s.slice(0, 301);
        const at = cut.lastIndexOf(' ');
        return (at > 150 ? cut.slice(0, at) : cut.slice(0, 300)).replace(/[\s,;:.\u2014-]+$/, '') + '\u2026';
      },
      // header form so the language prefix is whatever Zola generated
      searchPageUrl(q) {
        const form = document.querySelector('[data-search]');
        const base = (form && form.getAttribute('action')) || '/search/';
        return base + (base.indexOf('?') < 0 ? '?' : '&') + 'q=' + encodeURIComponent(q);
      },
      query(q) {
        return this.loadIndex().then(({ idx, docs }) => {
          if (!q.trim()) return [];
          return idx.search(q, { fields: { title: { boost: 3 }, body: { boost: 1 } }, bool: 'AND', expand: true })
            .slice(0, 25)
            .map((r) => {
              const d = docs[r.ref] || {};
              // the tour and the language both have "Tuples", so say where it is
              const at = this.metaEntry && this.metaEntry(r.ref);
              const where = at && at.trail !== 'Portal' && at.trail !== 'Page' ? at.trail : '';
              return { href: r.ref, title: d.title || r.ref, where: where, trail: this.searchTrail(d.body) };
            });
        });
      },
      mountSpotlight() {
        const box = document.createElement('div');
        box.className = 'spotlight';
        box.hidden = true;
        box.innerHTML =
          '<div class="spotlight-scrim"></div>' +
          '<div class="spotlight-panel">' +
            '<div class="spotlight-field">' +
              '<span class="material-symbols-outlined">search</span>' +
              '<input type="search" placeholder="Search FunkTalk" autocomplete="off">' +
              '<button type="button" aria-label="Close"><span class="material-symbols-outlined">close</span></button>' +
            '</div>' +
            '<div class="spotlight-results scr"></div>' +
          '</div>';
        document.body.appendChild(box);
        const input = box.querySelector('input');
        const out = box.querySelector('.spotlight-results');
        const close = () => { box.hidden = true; };
        box.querySelector('.spotlight-scrim').addEventListener('click', close);
        box.querySelector('.spotlight-field button').addEventListener('click', close);
        document.addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); });
        input.addEventListener('input', () => {
          clearTimeout(this.spotT);
          this.spotT = setTimeout(() => {
            this.query(input.value).then((rows) => {
              out.innerHTML = rows.length
                ? rows.map((r) => '<a href="' + r.href + '"><span>' + this.esc(r.title) + (r.where ? '<small>' + this.esc(r.where) + '</small>' : '') + '</span><em>' + this.esc(r.trail) + '</em></a>').join('')
                : '<p class="muted">No pages match that search.</p>';
            }).catch((err) => {
              out.innerHTML = '<p class="muted">Search is unavailable — the index did not load.</p>';
              console.error('[search]', err);
            });
          }, 120);
        });
        input.addEventListener('keydown', (e) => {
          if (e.key !== 'Enter') return;
          e.preventDefault();
          const q = input.value.trim();
          if (!q) return;
          // a highlighted result wins; otherwise commit to the results page
          const sel = out.querySelector('a.is-active') || null;
          if (sel) { location.href = sel.getAttribute('href'); return; }
          location.href = this.searchPageUrl(q);
        });
        this.openSpotlight = () => {
          box.hidden = false;
          setTimeout(() => { input.focus(); input.select(); }, 40);
        };
        // the shortcut is a toggle: the same keystroke that opened the overlay
        // dismisses it, so ⌘K never has to be followed by a reach for Escape
        this.closeSpotlight = () => { box.hidden = true; };
        this.toggleSpotlight = () => {
          if (box.hidden) this.openSpotlight(); else this.closeSpotlight();
        };
      },
      esc(s) {
        return String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
      },
      // Suggestion rows lead with the page's own image where it has one and
      // start at the title where it does not — most entries are stubs, so a
      // placeholder frame on every one of them is a column of empty boxes.
      // The source is the same extra.preview_card_image the hover cards use.
      suggestThumb(href) {
        // metaEntry, not pageMeta: a page with art but no summary has no hover
        // card, yet its thumbnail is still worth showing here
        const meta = (this.metaEntry && this.metaEntry(href)) || null;
        const img = meta && meta.image;
        if (!img) return '';
        // any format the browser paints, including GIF, WebP and SVG. A vector
        // is fitted inside the 40px frame; a photo fills it (the CSS default).
        const fit = window.FunkTalk.mediaKind && window.FunkTalk.mediaKind(img) === 'svg'
          ? ' style="object-fit:contain;padding:4px"' : '';
        return '<span class="sd-thumb"><img src="' + this.esc(img) + '" alt="" loading="lazy" decoding="async"' + fit + '></span>';
      },
      // The header field is a search field, so it suggests pages: a panel of
      // hits drops under the bar (Wikipedia's shape) and Enter commits to the
      // results page. It used to filter the entries rail instead, which
      // quietly destroyed the reader's place in the tree to answer a question
      // the rail was not asked.
      mountSuggest(form, input) {
        const drop = document.createElement('div');
        drop.className = 'search-drop';
        drop.hidden = true;
        form.appendChild(drop);
        let rows = [];
        const close = () => { drop.hidden = true; drop.innerHTML = ''; rows = []; };
        const active = () => drop.querySelector('a.is-active');
        const move = (d) => {
          if (!rows.length) return;
          const cur = active();
          let i = cur ? rows.indexOf(cur) + d : (d > 0 ? 0 : rows.length - 1);
          if (i < 0) i = rows.length - 1;
          if (i >= rows.length) i = 0;
          if (cur) cur.classList.remove('is-active');
          rows[i].classList.add('is-active');
          // keep the highlight inside the scroll box without scrollIntoView
          const r = rows[i];
          const top = r.offsetTop, bot = top + r.offsetHeight;
          if (top < drop.scrollTop) drop.scrollTop = top;
          else if (bot > drop.scrollTop + drop.clientHeight) drop.scrollTop = bot - drop.clientHeight;
        };
        const paint = (q, hits) => {
          if (!hits.length) {
            drop.innerHTML = '<p class="search-drop-empty">No pages match ' +
              '\u201C' + this.esc(q) + '\u201D.</p>';
          } else {
            drop.innerHTML = hits.slice(0, 10).map((r) =>
              '<a href="' + this.esc(r.href) + '">' +
                this.suggestThumb(r.href) +
                '<span class="sd-text">' +
                  '<span class="sd-title">' + this.esc(r.title) + (r.where ? '<small>' + this.esc(r.where) + '</small>' : '') + '</span>' +
                  '<span class="sd-sub">' + this.esc(r.trail) + '</span>' +
                '</span>' +
              '</a>').join('') +
              '<a class="sd-all" href="' + this.esc(this.searchPageUrl(q)) + '">' +
                '<span class="material-symbols-outlined">search</span>' +
                '<span>Search all pages</span>' +
              '</a>';
          }
          rows = Array.prototype.slice.call(drop.querySelectorAll('a'));
          drop.scrollTop = 0;
          drop.hidden = false;
        };
        const run = () => {
          const q = input.value.trim();
          if (!q) return close();
          this.query(q).then((hits) => {
            // a slower query for an older keystroke must not overwrite the panel
            if (input.value.trim() !== q) return;
            paint(q, hits);
          }).catch((err) => {
            drop.innerHTML = '<p class="search-drop-empty">Search is unavailable \u2014 the index did not load.</p>';
            drop.hidden = false;
            console.error('[search]', err);
          });
        };
        input.addEventListener('input', () => {
          clearTimeout(this.dropT);
          this.dropT = setTimeout(run, 120);
        });
        input.addEventListener('focus', () => { if (input.value.trim()) run(); });
        input.addEventListener('keydown', (e) => {
          if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); move(e.key === 'ArrowDown' ? 1 : -1); return; }
          if (e.key === 'Escape') { close(); return; }
          if (e.key !== 'Enter') return;
          const sel = active();
          // with a row highlighted Enter follows it; otherwise the form submits
          // to the results page on its own
          if (sel) { e.preventDefault(); location.href = sel.getAttribute('href'); }
          else close();
        });
        document.addEventListener('click', (e) => { if (!form.contains(e.target)) close(); });
      },
      mountSearch() {
        if (this.searchBound) return;
        this.searchBound = true;
        const hint = document.querySelector('[data-search-hint]');
        const mac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
        if (hint) hint.textContent = mac ? '\u2318K' : 'Ctrl K';
        const form = document.querySelector('[data-search]');
        const input = form && form.querySelector('input');
        document.addEventListener('keydown', (e) => {
          // extra.disableShortcuts (see base.html) — a page with no chrome has
          // nothing for this to open
          if (document.body.hasAttribute('data-no-shortcuts')) return;
          if ((e.metaKey || e.ctrlKey) && (e.key === 'k' || e.key === 'K')) {
            e.preventDefault();
            // one behaviour everywhere: the overlay is the search surface
            (this.toggleSpotlight || this.openSpotlight)();
          }
        });
        this.mountSpotlight();
        if (form && input) {
          // Writing these custom properties dirties layout on the very element
          // the ResizeObserver watches, which is enough to make the browser
          // report an undelivered-notification loop. Values are cached and only
          // written when one actually changed.
          const lastW = {};
          const put = (k, v) => {
            if (lastW[k] === v) return;
            lastW[k] = v;
            form.style.setProperty(k, v);
          };
          const setW = () => {
            const fr = form.getBoundingClientRect();
            const ir = input.getBoundingClientRect();
            put('--hintoff', Math.max(0, Math.round(fr.right - ir.right)) + 'px');
            // The panel spans the field plus the Search button. The form's own
            // right edge is NOT the button's: the form is a full-width flex
            // child of the header, so the last visible control has to be
            // measured rather than assumed.
            const btn = form.querySelector('button[type="submit"], button');
            const right = btn ? btn.getBoundingClientRect().right : ir.right;
            put('--dropx', Math.round(ir.left - fr.left) + 'px');
            put('--dropw', Math.round(Math.max(ir.width, right - ir.left)) + 'px');
          };
          setW();
          window.addEventListener('resize', setW);
          if (window.ResizeObserver) new ResizeObserver(() => requestAnimationFrame(setW)).observe(form);
        }
        // typing in the header field opens suggestions under the bar
        if (form && input) this.mountSuggest(form, input);
        const icon = form && form.querySelector('span.material-symbols-outlined');
        if (icon) icon.addEventListener('click', () => this.openSpotlight());
        // results page: read ?q= and render matches
        const out = document.querySelector('[data-search-results]');
        if (!out) return;
        const q = new URLSearchParams(location.search).get('q') || '';
        if (input) input.value = q;
        if (!q.trim()) {
          out.innerHTML = '<p class="muted">Type a query in the header field, or press ' +
            (mac ? '\u2318K' : 'Ctrl K') + ' to search.</p>';
          return;
        }
        out.innerHTML = '<p class="muted">Searching…</p>';
        this.query(q).then((rows) => {
          out.innerHTML = rows.length
            ? rows.map((r) => '<a class="card" href="' + r.href + '"><span class="card-title">' +
                this.esc(r.title) + (r.where ? '<small>' + this.esc(r.where) + '</small>' : '') + '</span><span class="card-sub">' + this.esc(r.trail) + '</span></a>').join('')
            : '<p class="muted">Nothing matches that query.</p>';
        }).catch((err) => {
          out.innerHTML = '<p class="muted">Search is unavailable — the index did not load.</p>';
          console.error('[search]', err);
        });
      }
    },
    render: function () { this.mountSearch(); }
  });
})();
