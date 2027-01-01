// toc — active-section tracking for Zola's page.toc, with the same
// drifting probe line the prototype used so short trailing sections get a turn.
(function () {
  window.FunkTalk.add({
    name: 'toc',
    methods: {
      mountToc() {
        if (this.tocBound) return;
        this.tocBound = true;
        this.tocLinks = Array.prototype.slice.call(document.querySelectorAll('[data-sec]'));
        if (!this.tocLinks.length) return;
        this.tocLinks.forEach((a) => a.addEventListener('click', (e) => {
          const el = document.getElementById(a.getAttribute('data-sec'));
          if (!el) return;
          e.preventDefault();
          this.tocLock = Date.now() + 1200;
          this.tocActive = a.getAttribute('data-sec');
          this.paintToc();
          window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 70, behavior: 'smooth' });
        }));
        const onScroll = () => {
          if (this.tocRaf) return;
          this.tocRaf = requestAnimationFrame(() => { this.tocRaf = 0; this.trackToc(); });
        };
        window.addEventListener('scroll', onScroll, { passive: true });
        // geometry is only re-measured on resize; reading scrollHeight and
        // every heading rect per frame was forcing a layout on each scroll
        const drop = () => { this.tocGeom = null; };
        window.addEventListener('resize', drop);
        if (window.ResizeObserver) new ResizeObserver(drop).observe(document.body);
        this.trackToc();
      },
      trackToc() {
        if (this.tocLock && Date.now() < this.tocLock) return this.paintToc();
        const vh = window.innerHeight;
        if (!this.tocGeom) {
          this.tocGeom = { h: document.body.scrollHeight, tops: {} };
          this.tocLinks.forEach((a) => {
            const id = a.getAttribute('data-sec');
            const el = document.getElementById(id);
            if (el) this.tocGeom.tops[id] = el.getBoundingClientRect().top + window.scrollY;
          });
        }
        const remaining = Math.max(0, this.tocGeom.h - vh - window.scrollY);
        const drift = Math.min(1, Math.max(0, 1 - remaining / vh));
        const probe = Math.max(120, vh * (0.34 + 0.5 * drift));
        let active = this.tocLinks.length ? this.tocLinks[0].getAttribute('data-sec') : '';
        const y = window.scrollY;
        this.tocLinks.forEach((a) => {
          const id = a.getAttribute('data-sec');
          const top = this.tocGeom.tops[id];
          if (top !== undefined && top - y <= probe) active = id;
        });
        this.tocActive = active;
        this.paintToc();
      },
      paintToc() {
        (this.tocLinks || []).forEach((a) => {
          a.classList.toggle('is-active', a.getAttribute('data-sec') === this.tocActive);
        });
      }
    },
    render: function () { this.mountToc(); this.paintToc(); }
  });
})();
