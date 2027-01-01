// tabs — [data-tabs] strips.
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
    name: 'tabs',
    methods: {
      mountTabs() {
        const r = this.rootRef.current;
        if (!r) return;
        const self = this;
        r.querySelectorAll('[data-tabs]').forEach((host) => {
          if (host.getAttribute('data-mounted')) return;
          host.setAttribute('data-mounted', '1');
          const panels = Array.prototype.filter.call(host.children, (el) => el.hasAttribute('data-tab'));
          if (!panels.length) return;
          const strip = document.createElement('div');
          strip.style.cssText = 'display:flex;gap:2px;overflow-x:auto;border-bottom:1px solid var(--bd);';
          const panel = document.createElement('div');
          panel.style.cssText = 'border:1px solid var(--bd);border-top:0;border-radius:0 0 4px 4px;background:var(--p1);padding:16px 18px;';
          const tabs = panels.map((p, i) => {
            const b = document.createElement('button');
            b.type = 'button';
            b.textContent = p.getAttribute('data-tab') || 'Tab ' + (i + 1);
            b.style.cssText = 'border:0;background:transparent;padding:8px 14px;margin-bottom:-1px;font-family:inherit;font-size:14px;cursor:pointer;border-bottom:2px solid transparent;white-space:nowrap;';
            strip.appendChild(b);
            // the panel supplies the padding; a markdown paragraph's own top
            // and bottom margins on top of it read as a lopsided box
            const first = p.firstElementChild, last = p.lastElementChild;
            if (first) first.style.marginTop = '0';
            if (last) last.style.marginBottom = '0';
            panel.appendChild(p);
            return b;
          });
          const show = (n) => {
            tabs.forEach((b, i) => {
              const on = i === n;
              b.style.borderBottomColor = on ? 'var(--a)' : 'transparent';
              b.style.color = on ? 'var(--tx)' : 'var(--tx2)';
              b.style.fontWeight = on ? '600' : '400';
              panels[i].style.display = on ? '' : 'none';
            });
            // a panel that was display:none had no width to draw into, so
            // anything canvas-backed inside it renders now that it has one.
            // A task rather than a frame: layout for the panel that just
            // stopped being display:none has landed by the time this runs.
            setTimeout(() => { if (self.runModules) self.runModules(); }, 0);
          };
          tabs.forEach((b, i) => b.addEventListener('click', () => show(i)));
          host.textContent = '';
          host.append(strip, panel);
          show(0);
        });
      }
    },
    render: function () {
    this.mountTabs();
    }
  });
})();
