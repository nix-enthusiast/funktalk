// table — puts every article table in a horizontal scroller.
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
    name: 'table',
    methods: {
      wrapTables() {
        const r = this.rootRef.current;
        if (!r) return;
        // A markdown table has no wrapper of its own, so a four-column one
        // widens the whole page on a phone instead of scrolling. The wrapper
        // is a progressive enhancement: without JS the table still renders,
        // it just overflows as before.
        r.querySelectorAll('article table').forEach((tb) => {
          const parent = tb.parentElement;
          if (!parent || parent.classList.contains('scroll-x')) return;
          // blocks own their own scrolling chrome (.block-body is overflow-x)
          if (tb.closest('.block, .callout, figure, .infobox')) return;
          const box = document.createElement('div');
          box.className = 'scroll-x';
          parent.insertBefore(box, tb);
          box.appendChild(tb);
        });
      }
    },
    render: function () {
      this.wrapTables();
    }
  });
})();
