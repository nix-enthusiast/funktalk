// code-block — copy/run actions, output blocks, the runner registry, language tags.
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
    name: 'code-block',
    methods: {
      loadRunner(lang) {
        if (!this.runnerCache) this.runnerCache = {};
        if (this.runnerCache[lang]) return this.runnerCache[lang];
        const p = (this.registry || (this.registry = fetch((window.FunkTalk && window.FunkTalk.runners) || 'runners.json').then((r) => r.json()).catch(() => ({}))))
          .then((reg) => {
            const path = reg[lang];
            if (!path) throw new Error('No runner registered for "' + lang + '".');
            // resolve against the registry URL so nested pages import correctly
        const base = (window.FunkTalk && window.FunkTalk.runners) || './runners.json';
        return import(new URL(path, new URL(base, location.href)).href);
          })
          .then(async (mod) => {
            if (mod.setup) await mod.setup();
            const run = mod.run || mod.default;
            if (typeof run !== 'function') throw new Error('Runner for "' + lang + '" exports no run().');
            return {
              run: run,
              warm: mod.warm || null,
              label: mod.label || lang,
              persistent: !!mod.persistent,
              createContext: mod.createContext || null,
              disposeContext: mod.disposeContext || null
            };
          });
        this.runnerCache[lang] = p;
        return p;
      },
      // The code component emits a markdown fence, so Zola highlights it and
      // returns a <pre> the block does not yet know about. Stamp the id onto
      // it (copy/run read text through data-code) and mark it decorated, since
      // it already sits inside a .block with its header.
      adoptHighlighted() {
        const r = this.rootRef.current;
        if (!r) return;
        r.querySelectorAll('[data-code-host]').forEach((host) => {
          if (host.getAttribute('data-adopted')) return;
          const pre = host.querySelector('pre');
          if (!pre) return;
          host.setAttribute('data-adopted', '1');
          pre.setAttribute('data-code', host.getAttribute('data-code-host'));
          const lang = host.getAttribute('data-lang');
          if (lang && !pre.getAttribute('data-lang')) pre.setAttribute('data-lang', lang);
          pre.setAttribute('data-decorated', '1');
        });
      },
      // Zola highlights fenced code itself (Giallo, class output) and emits
      // <pre data-lang="…"> — with data-name / data-copy from ```lang,name=…,copy.
      // Give those the same header bar as an authored block, so content can use
      // plain fences instead of calling the code component.
      decorateFences() {
        const r = this.rootRef.current;
        if (!r) return;
        r.querySelectorAll('article pre[data-lang], article pre.giallo').forEach((pre, i) => {
          if (pre.hasAttribute('data-code') || pre.hasAttribute('data-dot') ||
              pre.hasAttribute('data-chart') || pre.getAttribute('data-decorated')) return;
          pre.setAttribute('data-decorated', '1');
          const code = pre.querySelector('code');
          if (!pre.hasAttribute('data-lang') && code && code.getAttribute('data-lang')) {
            pre.setAttribute('data-lang', code.getAttribute('data-lang'));
            if (code.getAttribute('data-name')) pre.setAttribute('data-name', code.getAttribute('data-name'));
            if (code.hasAttribute('data-copy')) pre.setAttribute('data-copy', '');
          }
          const id = 'fence-' + i;
          pre.setAttribute('data-code', id);
          const wrap = document.createElement('div');
          wrap.className = 'block';
          const head = document.createElement('div');
          head.className = 'block-head';
          const label = document.createElement('span');
          label.className = 'block-label';
          label.textContent = pre.getAttribute('data-name') || 'Code';
          const tag = document.createElement('span');
          tag.className = 'block-tag';
          tag.setAttribute('data-tag-for', id);
          head.append(label, tag);
          if (pre.getAttribute('data-name') !== 'Output') {
            const b = document.createElement('button');
            b.type = 'button';
            b.textContent = 'Copy';
            b.setAttribute('data-act', 'copy');
            b.setAttribute('data-target', id);
            head.appendChild(b);
          }
          // ```funk,name=Program is a whole program, so it can run
          if (pre.getAttribute('data-lang') === 'funk' && pre.getAttribute('data-name') === 'Program') {
            const run = document.createElement('button');
            run.type = 'button';
            run.innerHTML = '<span class="material-symbols-outlined">play_arrow</span>Run';
            run.setAttribute('data-act', 'run');
            run.setAttribute('data-target', id);
            head.appendChild(run);
          }
          pre.parentNode.insertBefore(wrap, pre);
          wrap.append(head, pre);
        });
      },
      paintBlockTags() {
        const r = this.rootRef.current;
        if (!r) return;
        r.querySelectorAll('[data-tag-for]').forEach((el) => {
          const id = el.getAttribute('data-tag-for');
          const src = r.querySelector('[data-code="' + id + '"], [data-dot="' + id + '"], [data-chart="' + id + '"]');
          if (!src) return;
          const tag = src.getAttribute('data-lang') || src.getAttribute('data-engine') || '';
          if (!tag || tag === 'plain') { el.style.display = 'none'; return; }
          el.style.display = '';
          el.textContent = tag;
        });
      },
      async runCode(id) {
        const src = this.rootRef.current.querySelector('[data-code="' + id + '"]');
        const lang = (src && src.getAttribute('data-lang')) || 'javascript';
        const lines = [];
        const push = (kind) => (...args) =>
          lines.push({ kind: kind, text: args.map((a) => (typeof a === 'string' ? a : String(a))).join(' ') });
        const api = { log: push('out'), err: push('err'), error: push('err') };
        this.showOutput(id, [{ kind: 'muted', text: 'Running\u2026' }]);
        let runner = null;
        let ctx = null;
        try {
          runner = await this.loadRunner(lang);
          // A code block is a whole program, so it gets a FRESH context each
          // run — only consoles keep one (see js/console.js).
          if (runner.createContext) ctx = await runner.createContext();
          const ret = await runner.run(this.blockText(id), api, ctx);
          if (ret) lines.push({ kind: 'out', text: String(ret) });
        } catch (err) {
          lines.push({ kind: 'err', text: String(err && err.message ? err.message : err) });
        } finally {
          if (runner && runner.disposeContext && ctx) {
            try { runner.disposeContext(ctx); } catch (e) {}
          }
        }
        this.showOutput(id, lines.length ? lines : [{ kind: 'muted', text: '(no output)' }]);
      },
      showOutput(id, out) {
        const src = document.querySelector('[data-code="' + id + '"]');
        if (!src) return;
        const host = src.parentElement;
        const prev = document.getElementById('output-' + id);
        if (prev) prev.remove();
        const box = document.createElement('div');
        box.id = 'output-' + id;
        box.setAttribute('data-output-for', id);
        box.style.cssText = 'margin-top:8px;';
        const bar = document.createElement('div');
        bar.style.cssText = 'display:flex;align-items:center;gap:8px;padding:6px 10px 6px 14px;background:var(--p2);border:1px solid var(--bd);border-bottom:0;border-radius:4px 4px 0 0;';
        const label = document.createElement('span');
        label.textContent = 'Output';
        label.style.cssText = 'font-size:11px;font-weight:700;letter-spacing:0.06em;text-transform:uppercase;color:var(--tx3);';
        const mk = (t, act) => {
          const b = document.createElement('button');
          b.type = 'button';
          b.textContent = t;
          b.setAttribute('data-act', act);
          b.setAttribute('data-target', id);
          b.style.cssText = 'border:1px solid var(--bd);background:var(--bg);border-radius:3px;padding:2px 9px;font-family:inherit;font-size:11.5px;color:var(--tx2);cursor:pointer;';
          return b;
        };
        const copy = mk('Copy', 'copy');
        copy.style.marginLeft = 'auto';
        bar.append(label, copy, mk('Close', 'close-output'));
        const pre = document.createElement('pre');
        pre.style.cssText = "margin:0;padding:12px 16px;background:var(--p1);border:1px solid var(--bd);border-radius:0 0 4px 4px;overflow-x:auto;font-family:'IBM Plex Mono',ui-monospace,monospace;font-size:13px;line-height:1.6;color:var(--tx);";
        // one <span> per line so stderr can carry its own colour while Copy
        // still yields the plain combined text. Capped: a run that prints tens
        // of thousands of lines would otherwise put that many nodes on the
        // page, and only the tail of such a run is ever read.
        const LIMIT = 4000;
        let rows = typeof out === 'string' ? [{ kind: 'out', text: out }] : out;
        const cut = rows.length - LIMIT;
        if (cut > 0) {
          rows = [{ kind: 'muted', text: '\u2026 ' + cut + ' earlier lines dropped' }].concat(rows.slice(cut));
        }
        rows.forEach((row, i) => {
          const line = document.createElement('span');
          line.textContent = (i ? '\n' : '') + row.text;
          if (row.kind === 'err') line.style.color = 'var(--errtx)';
          else if (row.kind === 'muted') line.style.color = 'var(--tx3)';
          pre.appendChild(line);
        });
        if (rows.some((row) => row.kind === 'err')) {
          const badge = document.createElement('span');
          badge.textContent = 'stderr';
          badge.style.cssText = 'font-size:10.5px;font-weight:700;letter-spacing:0.06em;text-transform:uppercase;color:var(--errtx);';
          bar.insertBefore(badge, bar.children[1]);
        }
        box.append(bar, pre);
        host.appendChild(box);
      },
      onBlockClick(e) {
        const btn = e.target.closest && e.target.closest('[data-act]');
        if (!btn || !this.rootRef.current.contains(btn)) return;
        const act = btn.getAttribute('data-act');
        const id = btn.getAttribute('data-target');
        if (act === 'copy') {
          e.preventDefault();
          this.copyText(this.blockText(id, btn), btn);
        } else if (act === 'run') {
          e.preventDefault();
          this.runCode(id);
        } else if (act === 'png') {
          e.preventDefault();
          this.exportPng(id, btn);
        } else if (act === 'close-output') {
          e.preventDefault();
          const box = document.getElementById('output-' + id);
          if (box) box.remove();
        }
      },
      // A figure downloads as the picture it shows, not as its source. Charts
      // are already a canvas; Graphviz is SVG, so it goes through an offscreen
      // canvas first. 2x either way — a 1x wiki figure looks soft when opened.
      exportPng(id, btn) {
        const root = this.rootRef.current;
        if (!root) return;
        const done = (ok) => {
          if (!btn) return;
          const was = btn.textContent;
          btn.textContent = ok ? 'Saved' : 'Failed';
          clearTimeout(btn.__pngT);
          btn.__pngT = setTimeout(() => { btn.textContent = was; }, 1400);
        };
        const save = (blob) => {
          if (!blob) return done(false);
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = id + '.png';
          a.click();
          setTimeout(() => URL.revokeObjectURL(url), 1e3);
          done(true);
        };
        const scale = 2;
        const chart = root.querySelector('[data-chart-target="' + id + '"] canvas');
        if (chart) {
          // uPlot already renders at devicePixelRatio, so re-scaling here would
          // double-count it: copy onto a canvas with the theme background under
          // it, since the plot canvas itself is transparent.
          const out = document.createElement('canvas');
          out.width = chart.width;
          out.height = chart.height;
          const c = out.getContext('2d');
          c.fillStyle = getComputedStyle(root).getPropertyValue('--bg').trim() || '#fff';
          c.fillRect(0, 0, out.width, out.height);
          c.drawImage(chart, 0, 0);
          out.toBlob(save, 'image/png');
          return;
        }
        const svg = root.querySelector('[data-dot-target="' + id + '"] svg');
        if (!svg) return done(false);
        const box = svg.getBoundingClientRect();
        const w = Math.max(1, Math.round(box.width)), h = Math.max(1, Math.round(box.height));
        const clone = svg.cloneNode(true);
        clone.setAttribute('width', w);
        clone.setAttribute('height', h);
        const blob = new Blob([new XMLSerializer().serializeToString(clone)], { type: 'image/svg+xml;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const img = new Image();
        img.onload = () => {
          const out = document.createElement('canvas');
          out.width = w * scale;
          out.height = h * scale;
          const c = out.getContext('2d');
          c.fillStyle = getComputedStyle(root).getPropertyValue('--bg').trim() || '#fff';
          c.fillRect(0, 0, out.width, out.height);
          c.setTransform(scale, 0, 0, scale, 0, 0);
          c.drawImage(img, 0, 0, w, h);
          URL.revokeObjectURL(url);
          out.toBlob(save, 'image/png');
        };
        img.onerror = () => { URL.revokeObjectURL(url); done(false); };
        img.src = url;
      },
      blockText(id, btn) {
        if (btn && btn.getAttribute('data-act') === 'copy' && btn.closest('[data-output-for]')) {
          const pre = btn.closest('[data-output-for]').querySelector('pre');
          return pre ? pre.textContent : '';
        }
        const el = document.querySelector('[data-code="' + id + '"], [data-dot="' + id + '"], [data-chart="' + id + '"]');
        return el ? el.textContent : '';
      }
    },
    render: function () {
    if (!this.warmBound) {
      // the compiler is several megabytes, so it starts to load when somebody points at Run
      this.warmBound = true;
      document.addEventListener('pointerover', (e) => {
        const run = e.target.closest && e.target.closest('[data-act="run"]');
        const src = run && document.querySelector('[data-code="' + run.getAttribute('data-target') + '"]');
        if (src) this.loadRunner(src.getAttribute('data-lang')).then((r) => r.warm && r.warm()).catch(() => {});
      }, { passive: true });
    }
    this.adoptHighlighted();
    this.decorateFences();
    this.paintBlockTags();
    }
  });
})();
