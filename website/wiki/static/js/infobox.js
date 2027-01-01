// infobox — one "At a glance" box per page.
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
    name: 'infobox',
    methods: {
      enforceInfobox() {
        const r = this.rootRef.current;
        if (!r) return;
        const boxes = r.querySelectorAll('article [data-infobox]');
        for (let i = 1; i < boxes.length; i++) boxes[i].remove();
      }
    },
    render: function () {
    this.enforceInfobox();
    }
  });
})();
