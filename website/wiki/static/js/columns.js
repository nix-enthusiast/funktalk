// columns — [data-columns] grids.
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
    name: 'columns',
    methods: {
      mountColumns() {
        const r = this.rootRef.current;
        if (!r) return;
        const narrow = this.state.w < 720;
        r.querySelectorAll('[data-columns]').forEach((host) => {
          const kids = Array.prototype.filter.call(host.children, (el) => !el.hasAttribute('data-column-break'));
          const size = host.getAttribute('data-size') || 'regular';
          const first = size === 'small' ? '1fr' : (size === 'large' ? '2fr' : '1fr');
          const rest = size === 'small' ? '2fr' : '1fr';
          host.style.display = 'grid';
          host.style.gap = '20px';
          host.style.alignItems = 'start';
          host.style.gridTemplateColumns = narrow || kids.length < 2
            ? '1fr'
            : first + ' ' + new Array(kids.length - 1).fill(rest).join(' ');
          Array.prototype.forEach.call(host.children, (el) => {
            if (el.hasAttribute('data-column-break')) el.style.display = 'none';
          });
        });
      }
    },
    render: function () {
    this.mountColumns();
    }
  });
})();
