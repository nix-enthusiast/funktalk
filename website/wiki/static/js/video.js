// video — playback hygiene for <video> figures.
(function () {
  window.FunkTalk = window.FunkTalk || { modules: [] };
  // registered by name, so a double script load replaces rather than duplicates
  window.FunkTalk.add = window.FunkTalk.add || function (m) {
    const at = window.FunkTalk.modules.findIndex((x) => x.name === m.name);
    if (at < 0) window.FunkTalk.modules.push(m); else window.FunkTalk.modules[at] = m;
  };
  window.FunkTalk.add({
    name: 'video',
    methods: {
      mountVideos() {
        const r = this.rootRef.current;
        if (!r) return;
        r.querySelectorAll('video').forEach((v) => {
          if (v.getAttribute('data-mounted')) return;
          v.setAttribute('data-mounted', '1');
          v.setAttribute('controls', '');
          v.setAttribute('playsinline', '');
          // only one figure plays at a time
          v.addEventListener('play', () => {
            r.querySelectorAll('video, audio').forEach((o) => { if (o !== v && !o.paused) o.pause(); });
          });
        });
      }
    },
    render: function () {
      this.mountVideos();
    }
  });
})();
