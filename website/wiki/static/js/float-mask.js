// float-mask — block/float collisions. Prose wraps a float naturally; a
// structural block (callout, figure, fence, table, chart) drops below it and
// keeps its full width, so nothing is ever visually clipped or narrowed.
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
    name: 'float-mask',
    methods: {
      fixFloats() {
        const r = this.rootRef.current;
        if (!r) return;
        const art = r.querySelector('article');
        if (!art) return;
        // start from a clean slate: last pass's decisions are stale as soon as
        // the width, the theme or the page changes
        art.querySelectorAll('[data-float-clear]').forEach((el) => {
          el.style.clear = '';
          el.removeAttribute('data-float-clear');
        });
        // legacy attributes from the mask/push era, in case a stale DOM survives
        art.querySelectorAll('[data-float-mask],[data-float-push]').forEach((el) => {
          el.style.maskImage = '';
          el.style.webkitMaskImage = '';
          el.style.marginRight = '';
          el.removeAttribute('data-float-mask');
          el.removeAttribute('data-float-push');
        });
        const floats = Array.prototype.filter.call(art.querySelectorAll('*'), (el) => {
          const f = getComputedStyle(el).float;
          return f === 'right' || f === 'left';
        });
        if (!floats.length) return;
        const boxes = Array.prototype.filter.call(art.children, (el) => /^(DIV|FIGURE|PRE|TABLE|BLOCKQUOTE|DETAILS)$/.test(el.tagName));
        boxes.forEach((box) => {
          const hit = floats.find((f) => {
            if (box === f || box.contains(f) || f.contains(box)) return false;
            // recompute per box: clearing one box moves everything after it
            const fr = f.getBoundingClientRect();
            const br = box.getBoundingClientRect();
            if (!br.height || !fr.height) return false;
            if (br.bottom <= fr.top + 2 || br.top >= fr.bottom - 2) return false;
            const side = getComputedStyle(f).float;
            return side === 'right' ? br.right > fr.left + 2 : br.left < fr.right - 2;
          });
          if (!hit) return;
          box.style.clear = getComputedStyle(hit).float;
          box.setAttribute('data-float-clear', '1');
        });
      }
    },
    render: function () {
    requestAnimationFrame(() => this.fixFloats());
    }
  });
})();
