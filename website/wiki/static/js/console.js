// console — interactive [data-term] consoles, driven by the SAME runner
// registry as code blocks (runners.json). The console keeps ONE context for
// its whole session, so variables, functions and imports persist between
// lines; a code block gets a fresh one per run.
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
    name: 'console',
    methods: {
      mountTerminals() {
        const r = this.rootRef.current;
        if (!r) return;
        if (!this.terms) this.terms = {};
        r.querySelectorAll('[data-term]').forEach((host) => {
          if (host.getAttribute('data-mounted')) return;
          host.setAttribute('data-mounted', '1');
          const id = host.getAttribute('data-term') || 'term';
          const lang = host.getAttribute('data-lang') || 'javascript';
          const st = this.terms[id] || (this.terms[id] = { no: 1, hist: [], histAt: 0, lang: lang });
          const MONO = "font-family:'IBM Plex Mono',ui-monospace,monospace;";
          host.textContent = '';

          const bar = document.createElement('div');
          bar.style.cssText = 'display:flex;align-items:center;gap:8px;padding:6px 10px 6px 14px;background:var(--p2);border:1px solid var(--bd);border-bottom:0;border-radius:4px 4px 0 0;';
          const label = document.createElement('span');
          label.textContent = host.getAttribute('data-label') || 'Console';
          label.style.cssText = 'font-size:11px;font-weight:700;letter-spacing:0.06em;text-transform:uppercase;color:var(--tx3);';
          const mkBtn = (t, first) => {
            const b = document.createElement('button');
            b.type = 'button';
            b.textContent = t;
            b.style.cssText = (first ? 'margin-left:auto;' : '') + 'border:1px solid var(--bd);background:var(--bg);border-radius:3px;padding:2px 9px;font-family:inherit;font-size:11.5px;color:var(--tx2);cursor:pointer;';
            return b;
          };
          const clear = mkBtn('Clear', true);
          // Clear wipes the screen only — the context survives, which is the
          // point of a session. Reset discards it and starts clean.
          const reset = mkBtn('Reset');
          bar.append(label, clear, reset);

          const view = document.createElement('div');
          view.className = 'scr';
          view.style.cssText = 'height:' + (host.getAttribute('data-height') || 380) + 'px;overflow-y:auto;padding:14px 16px;background:var(--p1);border-left:1px solid var(--bd);border-right:1px solid var(--bd);' + MONO + 'font-size:13.5px;line-height:1.65;cursor:text;';
          const hint = document.createElement('div');
          hint.textContent = 'Type an expression and press Enter. Shift+Enter inserts a new line; \u2191 and \u2193 walk the history.';
          hint.style.cssText = 'color:var(--tx3);white-space:pre-wrap;';
          view.append(hint);

          const row = document.createElement('div');
          row.style.cssText = 'display:flex;align-items:flex-start;gap:8px;padding:10px 16px;background:var(--p1);border:1px solid var(--bd);border-radius:0 0 4px 4px;' + MONO + 'font-size:13.5px;line-height:1.65;';
          const ps = document.createElement('span');
          ps.style.cssText = 'flex-shrink:0;margin:0;padding:0;line-height:inherit;color:var(--a);';
          const input = document.createElement('textarea');
          input.rows = 1;
          input.spellcheck = false;
          input.placeholder = host.getAttribute('data-placeholder') ||
            (lang === 'javascript' || lang === 'js' ? 'e.g. [1,2,3].map(n => n * 2)' : 'e.g. an expression in ' + lang);
          // a textarea carries UA padding and its own vertical metrics; zero both so
          // its first line sits on the prompt's line
          input.style.cssText = 'display:block;flex:1;min-width:0;margin:0;padding:0;border:0;outline:none;resize:none;overflow:hidden;background:transparent;font-family:inherit;font-size:inherit;line-height:inherit;vertical-align:top;color:var(--tx);';
          row.append(ps, input);
          host.append(bar, view, row);

          const setPrompt = () => { ps.textContent = this.termPrompt(st.no); };
          const grow = () => { input.style.height = 'auto'; input.style.height = Math.min(input.scrollHeight, 160) + 'px'; };

          // Output is BUFFERED, never appended line by line. The old emit()
          // appended one node per line and then read view.scrollHeight, which
          // forces a synchronous layout — against a document that grows with
          // every line. `for i=1,3000 do print(i) end` therefore cost 3000
          // full layout passes over an ever-longer screen and locked the tab;
          // the interpreter itself finishes that loop in about a millisecond.
          // Lines now queue and land as one fragment in one task, with a
          // single scroll read for the whole batch.
          const MAX_LINES = 4000; // retained on screen
          let queue = [];
          let flushT = 0;
          const mkLine = (prompt, text, kind) => {
            const line = document.createElement('div');
            line.style.cssText = 'display:flex;gap:8px;white-space:pre-wrap;word-break:break-word;';
            const p = document.createElement('span');
            p.style.cssText = 'flex-shrink:0;color:var(--a);';
            p.textContent = prompt;
            const t = document.createElement('span');
            t.textContent = text;
            t.style.color = kind === 'err' ? 'var(--errtx)' : (kind === 'muted' ? 'var(--tx3)' : 'var(--tx)');
            line.append(p, t);
            return line;
          };
          const flush = () => {
            flushT = 0;
            if (!queue.length) return;
            let rows = queue;
            queue = [];
            let dropped = 0;
            // a runaway printer shows its tail only, so no single batch can
            // grow the screen past the cap
            const cut = rows.length - MAX_LINES;
            if (cut > 0) {
              dropped += cut;
              rows = rows.slice(cut);
            }
            const frag = document.createDocumentFragment();
            rows.forEach((row) => frag.append(mkLine(row[0], row[1], row[2])));
            view.append(frag);
            let over = view.childElementCount - MAX_LINES;
            while (over-- > 0 && view.firstElementChild) {
              // the hint and the notice itself are furniture, not output
              const first = view.firstElementChild;
              if (first !== hint && first !== st.dropNode) dropped += 1;
              first.remove();
            }
            // The notice lives OUTSIDE the cap and is re-prepended after the
            // trim, or the very trim that made it necessary deletes it. One
            // node, always first, counting every line dropped this session.
            if (dropped) {
              st.dropped = (st.dropped || 0) + dropped;
              if (!st.dropNode) st.dropNode = mkLine('', '', 'muted');
              st.dropNode.lastElementChild.textContent =
                '\u2026 ' + st.dropped + ' earlier lines dropped';
              view.prepend(st.dropNode);
            }
            view.scrollTop = view.scrollHeight;
          };
          // a timeout, not rAF: a console left running in a background tab
          // still commits its output instead of stalling until it is looked at
          const emit = (prompt, text, kind) => {
            queue.push([prompt, text, kind]);
            if (!flushT) flushT = setTimeout(flush, 0);
          };
          // Clear and Reset drop whatever has not landed yet, or it would
          // arrive on the next tick and repopulate the screen they just wiped.
          const wipe = () => {
            queue = [];
            clearTimeout(flushT);
            flushT = 0;
            st.dropped = 0;
            st.dropNode = null;
            view.textContent = '';
            view.append(hint);
          };
          // one runner and one context per console, created on first use
          const session = () => {
            if (st.sessionP) return st.sessionP;
            st.sessionP = this.loadRunner(st.lang).then(async (runner) => {
              const ctx = runner.createContext ? await runner.createContext() : null;
              return { runner: runner, ctx: ctx };
            });
            return st.sessionP;
          };
          const run = async () => {
            const src = input.value;
            if (!src.trim()) return;
            emit(this.termPrompt(st.no), src, 'in');
            st.no += 1;
            st.hist.push(src);
            st.histAt = st.hist.length;
            input.value = '';
            setPrompt();
            grow();
            const api = {
              log: (...a) => emit('', a.map(String).join(' '), 'out'),
              err: (...a) => emit('', a.map(String).join(' '), 'err')
            };
            api.error = api.err;
            try {
              const s2 = await session();
              const ret = await s2.runner.run(src, api, s2.ctx);
              if (ret) emit('', String(ret), 'out');
            } catch (err) {
              emit('', String(err && err.message ? err.message : err), 'err');
            }
          };

          input.addEventListener('input', grow);
          input.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); run(); return; }
            if (e.key !== 'ArrowUp' && e.key !== 'ArrowDown') return;
            if (input.value.indexOf('\n') >= 0 || !st.hist.length) return;
            e.preventDefault();
            st.histAt = Math.max(0, Math.min(st.hist.length, st.histAt + (e.key === 'ArrowUp' ? -1 : 1)));
            input.value = st.histAt >= st.hist.length ? '' : st.hist[st.histAt];
            grow();
            input.setSelectionRange(input.value.length, input.value.length);
          });
          view.addEventListener('click', () => input.focus());
          clear.addEventListener('click', () => {
            wipe();
            st.no = 1;
            st.histAt = st.hist.length;
            setPrompt();
          });
          reset.addEventListener('click', () => {
            const dying = st.sessionP;
            st.sessionP = null;
            if (dying) {
              dying.then((s2) => {
                if (s2.runner.disposeContext && s2.ctx) {
                  try { s2.runner.disposeContext(s2.ctx); } catch (e) {}
                }
              }).catch(() => {});
            }
            wipe();
            st.no = 1;
            setPrompt();
            emit('', 'Session reset.', 'muted');
          });
          setPrompt();
          grow();
        });
      },
      termPrompt(n) {
        return (this.props.siteName || 'FunkTalk') + ':' + n + '> ';
      }
    },
    render: function () {
    this.mountTerminals();
    }
  });
})();
