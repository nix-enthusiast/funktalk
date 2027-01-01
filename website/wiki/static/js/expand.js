// expand — [data-expand] disclosures.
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
    name: 'expand',
    methods: {
      mountExpands() {
        const r = this.rootRef.current;
        if (!r) return;
        r.querySelectorAll('details[data-expand]').forEach((el) => {
          if (el.getAttribute('data-mounted')) return;
          el.setAttribute('data-mounted', '1');
          const sum = el.querySelector('summary');
          const body = el.querySelector('summary + *');
          if (!sum) return;
          el.style.cssText += ';border:1px solid var(--bd);border-radius:4px;overflow:hidden;background:var(--bg);';
          sum.style.cssText = 'display:flex;align-items:center;gap:10px;list-style:none;cursor:pointer;padding:10px 14px;background:var(--p2);font-size:14.5px;color:var(--tx);';
          const sym = document.createElement('span');
          sym.className = 'material-symbols-outlined';
          sym.textContent = el.getAttribute('data-symbol') || 'expand_more';
          sym.style.cssText = 'margin-left:auto;font-size:20px;line-height:1;color:var(--tx3);transition:transform 0.16s ease;';
          sum.appendChild(sym);
          if (body) {
            // the disclosure body owns its box: the padding is the whole gap, so a
            // trailing <p> margin does not add a second one underneath
            body.style.cssText += ';padding:12px 16px;margin:0;font-size:15px;line-height:1.65;';
            const kids = body.children;
            if (kids.length) {
              kids[0].style.marginTop = '0';
              kids[kids.length - 1].style.marginBottom = '0';
            }
          }
          const spin = el.getAttribute('data-spin') !== 'false';
          el.addEventListener('toggle', () => {
            sym.style.transform = el.open && spin ? 'rotate(180deg)' : 'none';
            sum.style.borderBottom = el.open ? '1px solid var(--bd)' : '';
          });
        });
      }
    },
    render: function () {
    this.mountExpands();
    }
  });
})();
