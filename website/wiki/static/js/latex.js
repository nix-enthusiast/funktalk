// latex — MathJax typesetting for inline and display math.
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
    name: 'latex',
    methods: {
      typesetMath() {
        if (this.mathKey === this.state.page && !this.mathForce) return;
        this.mathKey = this.state.page;
        this.mathForce = false;
        clearTimeout(this.mathTimer);
        this.mathTimer = setTimeout(() => {
          const mj = window.MathJax;
          if (mj && mj.typesetPromise) mj.typesetPromise([this.rootRef.current]).catch(() => {});
        }, 60);
      }
    },
    render: function () {
    this.typesetMath();
    }
  });
})();
