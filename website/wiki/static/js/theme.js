// theme — light/dark/auto, accent colour, language dropdown state.
(function () {
  window.FunkTalk.add({
    name: 'theme',
    methods: {
      mountTheme() {
        if (this.themeBound) return;
        this.themeBound = true;
        // applyTheme FIRST: setState re-runs every module, and the themed
        // renderers read --a off the root, so the variables have to be current
        // before that pass — otherwise they redraw with the old accent.
        const set = (t) => {
          localStorage.setItem('funktalk-theme', t);
          this.state.theme = t;
          this.applyTheme();
          this.setState({ theme: t });
          this.paintTheme();
          this.repaintThemed();
        };
        document.querySelectorAll('[data-theme-btn]').forEach((b) => {
          b.addEventListener('click', () => set(b.getAttribute('data-theme-btn')));
        });
        const input = document.querySelector('[data-accent-input]');
        if (input) {
          input.value = this.state.accent;
          input.addEventListener('input', () => {
            const v = input.value.trim();
            if (/^#([0-9a-f]{3}|[0-9a-f]{6})$/i.test(v)) localStorage.setItem('funktalk-accent', v);
            this.state.accent = input.value;
            this.applyTheme();
            this.setState({ accent: input.value });
            this.repaintThemed();
          });
        }
        if (window.matchMedia) {
          window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
            if (this.state.theme === 'auto') {
              this.applyTheme();
              this.runModules();
              this.repaintThemed();
            }
          });
        }
      },
      paintTheme() {
        document.querySelectorAll('[data-theme-btn]').forEach((b) => {
          b.classList.toggle('is-on', b.getAttribute('data-theme-btn') === this.state.theme);
        });
        // highlighting sheets follow the reader's choice, not the OS
        const dark = this.effectiveTheme() === 'dark';
        const gl = document.getElementById('giallo-light');
        const gd = document.getElementById('giallo-dark');
        if (gl) gl.disabled = dark;
        if (gd) gd.disabled = !dark;
        const sw = document.querySelector('[data-accent-swatch]');
        if (sw) sw.style.background = 'var(--a)';
        const lang = document.documentElement.lang;
        document.querySelectorAll('[data-lang-opt]').forEach((a) => {
          a.classList.toggle('is-on', a.getAttribute('data-lang-opt') === lang);
        });
      }
    },
    render: function () {
      this.mountTheme();
      this.paintTheme();
    }
  });
})();
