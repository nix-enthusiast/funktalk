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
              return { href: r.ref, title: d.title || r.ref, trail: (d.body || '').slice(0, 120) };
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
                ? rows.map((r) => '<a href="' + r.href + '"><span>' + r.title + '</span><em>' + r.trail + '</em></a>').join('')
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
          if ((e.metaKey || e.ctrlKey) && (e.key === 'k' || e.key === 'K')) {
            e.preventDefault();
            // one behaviour everywhere: the overlay is the search surface
            this.openSpotlight();
          }
        });
        this.mountSpotlight();
        if (form && input) {
          const setW = () => {
            const fr = form.getBoundingClientRect();
            const ir = input.getBoundingClientRect();
            form.style.setProperty('--hintoff', Math.max(0, Math.round(fr.right - ir.right)) + 'px');
          };
          setW();
          window.addEventListener('resize', setW);
          if (window.ResizeObserver) new ResizeObserver(setW).observe(form);
        }
        // typing in the header field narrows the entries rail live
        if (input) input.addEventListener('input', () => {
          const q = input.value.trim().toLowerCase();
          document.body.classList.toggle('entries-filtered', !!q);
          document.querySelectorAll('.entries .entry').forEach((a) => {
            const hit = !q || a.textContent.toLowerCase().indexOf(q) >= 0;
            const row = a.closest('.entry-parent') || a;
            a.classList.toggle('is-filtered', !hit);
            if (row !== a && q) {
              const any = row.querySelector('.entry:not(.is-filtered)');
              row.classList.toggle('is-filtered', !any);
            } else if (row !== a) {
              row.classList.remove('is-filtered');
            }
          });
        });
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
                r.title + '</span><span class="card-sub">' + r.trail + '</span></a>').join('')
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
