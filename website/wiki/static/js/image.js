// image — prefilled image locking and the zoom lightbox.
// Contract in js/README.md: methods mix onto the page component and render()
// runs on every pass, so each module guards its own work.
(function () {
  window.FunkTalk = window.FunkTalk || { modules: [] };
  // registered by name, so a double script load replaces rather than duplicates
  window.FunkTalk.add = window.FunkTalk.add || function (m) {
    const at = window.FunkTalk.modules.findIndex((x) => x.name === m.name);
    if (at < 0) window.FunkTalk.modules.push(m); else window.FunkTalk.modules[at] = m;
  };
  // shared with js/preview-card.js — first module to load defines it
  window.FunkTalk.mediaKind = window.FunkTalk.mediaKind || function (src) {
    const s = String(src || '');
    if (/^data:image\/svg/i.test(s)) return 'svg';
    const e = (s.split(/[?#]/)[0].match(/\.([a-z0-9]+)$/i) || ['', ''])[1].toLowerCase();
    if (e === 'svg' || e === 'svgz') return 'svg';
    if (e === 'gif' || e === 'webp' || e === 'avif' || e === 'apng') return 'anim';
    return 'raster';
  };
  window.FunkTalk.add({
    name: 'image',
    methods: {
      lockImages() {
        const r = this.rootRef.current;
        if (!r) return;
        // author-supplied images: click views them whole, no drop target
        r.querySelectorAll('img[data-zoom]').forEach((el) => {
          if (el.getAttribute('data-locked')) return;
          el.setAttribute('data-locked', '1');
          el.style.cursor = 'zoom-in';
          // still, animated and vector all live in the same block shell
          const src = el.getAttribute('src') || '';
          const kind = window.FunkTalk.mediaKind(src);
          el.setAttribute('data-kind', kind);
          el.style.maxWidth = '100%';
          el.style.height = 'auto';
          if (kind === 'svg') {
            // an SVG with only a viewBox has no intrinsic pixel size: let it take
            // the block's width rather than collapse to 0 or to 300x150
            el.style.width = el.getAttribute('width') ? '' : '100%';
          }
          // GIF, animated WebP and AVIF keep their own frames and their own
          // pixel grid: never smooth them into something they are not
          if (kind === 'anim') el.style.imageRendering = 'auto';
          el.addEventListener('click', () => this.setState({ zoom: el.getAttribute('src') }));
        });
      },
      paintZoom() {
        const el = this.zoomRef.current;
        if (!el) return;
        const src = this.state.zoom;
        el.style.backgroundImage = src ? 'url("' + src + '")' : 'none';
        document.body.classList.toggle('zoom-open', !!src);
        // a download action for the image currently zoomed
        const box = el.closest('.lightbox') || el.parentNode;
        if (!box) return;
        let dl = box.querySelector('.media-dl');
        if (!src) { if (dl) dl.remove(); return; }
        if (!dl) {
          dl = document.createElement('a');
          dl.className = 'media-dl';
          dl.setAttribute('download', '');
          dl.title = 'Download this image';
          dl.innerHTML = '<span class="material-symbols-outlined">download</span>Download';
          dl.addEventListener('click', (e) => e.stopPropagation());
          box.appendChild(dl);
        }
        dl.href = src;
        // keep the real extension on the download so gif and svg stay themselves
        const ext = (src.split(/[?#]/)[0].match(/\.([a-z0-9]+)$/i) || [])[1];
        dl.setAttribute('download', ext ? 'image.' + ext.toLowerCase() : '');
      }
    },
    render: function () {
    this.lockImages();
    this.paintZoom();
    }
  });
})();
