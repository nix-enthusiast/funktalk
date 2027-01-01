// audio — media sources for audio figures, plus the download action shared
// by audio and video blocks. See js/README.md for the module contract.
(function () {
  // the host defines FunkTalk.add; this guard only covers a module loading first
  window.FunkTalk = window.FunkTalk || { modules: [] };
  window.FunkTalk.add = window.FunkTalk.add || ((m) => window.FunkTalk.modules.push(m));
  window.FunkTalk.add({
    name: 'audio',
    methods: {
      loadMedia() {
        const r = this.rootRef.current;
        if (!r) return;
        r.querySelectorAll('[data-audio-src]').forEach((el) => {
          if (el.getAttribute('data-loaded')) return;
          el.setAttribute('data-loaded', '1');
          const url = el.getAttribute('data-audio-src');
          // the media stack refuses the served .wav response; the same bytes
          // decode fine from a blob, so fetch once and hand over a blob URL
          fetch(url).then((res) => res.blob()).then((blob) => {
            el.src = URL.createObjectURL(new Blob([blob], { type: 'audio/wav' }));
          }).catch(() => { el.src = url; });
        });
      },

      // Download action for audio and video figures. A plain download
      // attribute, so the browser saves the file instead of navigating.
      addMediaDownloads() {
        const r = this.rootRef.current;
        if (!r) return;
        r.querySelectorAll('figure.block audio, figure.block video').forEach((el) => {
          const fig = el.closest('figure.block');
          const head = fig && fig.querySelector('.block-head');
          if (!head || head.querySelector('.media-dl')) return;
          const srcEl = el.querySelector('source');
          const src = el.getAttribute('src') || (srcEl && srcEl.getAttribute('src'));
          if (!src) return;
          const a = document.createElement('a');
          a.className = 'media-dl';
          a.href = src;
          a.setAttribute('download', '');
          a.title = 'Download this file';
          a.innerHTML = '<span class="material-symbols-outlined">download</span>Download';
          head.appendChild(a);
        });
      }
    },
    render: function () {
      this.loadMedia();
      this.addMediaDownloads();
    }
  });
})();
