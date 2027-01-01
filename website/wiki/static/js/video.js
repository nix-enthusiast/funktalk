// video — playback hygiene for <video> figures, and format negotiation.
//
// A figure declares whatever files it has and the BROWSER picks. Every source
// is given a MIME type inferred from its extension, so the pick happens from
// the markup instead of a network round trip, and anything the media stack
// declares undecodable degrades to a download card rather than a dead frame
// with unusable controls. Nothing here whitelists a format: canPlayType is
// the only judge, so a container the browser learns tomorrow just works.
(function () {
  window.FunkTalk = window.FunkTalk || { modules: [] };
  // registered by name, so a double script load replaces rather than duplicates
  window.FunkTalk.add = window.FunkTalk.add || function (m) {
    const at = window.FunkTalk.modules.findIndex((x) => x.name === m.name);
    if (at < 0) window.FunkTalk.modules.push(m); else window.FunkTalk.modules[at] = m;
  };

  // Extension → container type. Deliberately wider than "formats that play":
  // canPlayType can only answer about a type it was told, so listing a
  // container the browser refuses costs nothing and listing none hides one it
  // would have accepted. No codec strings — the file's own extension cannot
  // know them, and a bare container type answers "maybe", which is enough.
  const MIME = {
    mp4: 'video/mp4', m4v: 'video/mp4', mov: 'video/quicktime',
    webm: 'video/webm', mkv: 'video/x-matroska',
    ogv: 'video/ogg', ogg: 'video/ogg', ogm: 'video/ogg',
    mpg: 'video/mpeg', mpeg: 'video/mpeg', m1v: 'video/mpeg', m2v: 'video/mpeg',
    ts: 'video/mp2t', m2ts: 'video/mp2t', mts: 'video/mp2t',
    '3gp': 'video/3gpp', '3g2': 'video/3gpp2',
    avi: 'video/x-msvideo', wmv: 'video/x-ms-wmv', asf: 'video/x-ms-asf',
    flv: 'video/x-flv', av1: 'video/mp4',
    m3u8: 'application/vnd.apple.mpegurl', mpd: 'application/dash+xml'
  };
  const extOf = (u) => (String(u || '').split(/[?#]/)[0].match(/\.([a-z0-9]+)$/i) || ['', ''])[1].toLowerCase();
  const mimeOf = (u) => MIME[extOf(u)] || '';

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
          this.videoSources(v);
          this.videoNegotiate(v);
          // only one figure plays at a time
          v.addEventListener('play', () => {
            r.querySelectorAll('video, audio').forEach((o) => { if (o !== v && !o.paused) o.pause(); });
          });
        });
      },

      // data-sources="clip.webm|clip.mp4|clip.mov" is the authoring shorthand
      // for alternates: one <source> per file, in the author's order of
      // preference, each stamped with its type. Sources written out by hand
      // keep whatever type they already carry.
      videoSources(v) {
        const list = (v.getAttribute('data-sources') || '').split(/[|,]/)
          .map((s) => s.trim()).filter(Boolean);
        if (list.length) {
          const have = {};
          v.querySelectorAll('source').forEach((s) => { have[s.getAttribute('src')] = 1; });
          list.forEach((src) => {
            if (have[src]) return;
            const s = document.createElement('source');
            s.setAttribute('src', src);
            v.appendChild(s);
          });
          v.removeAttribute('data-sources');
        }
        v.querySelectorAll('source').forEach((s) => {
          if (s.getAttribute('type')) return;
          const t = mimeOf(s.getAttribute('src'));
          if (t) s.setAttribute('type', t);
        });
      },

      // canPlayType answers '', 'maybe' or 'probably' per container. Empty
      // from EVERY typed candidate is a definite no, so the frame is replaced
      // before it paints a player that cannot work. A candidate with no type
      // (an extension we have no entry for) is left to the media stack, and
      // the error listener below catches it if the stack also gives up:
      // NETWORK_NO_SOURCE means every source was tried and none loaded.
      videoNegotiate(v) {
        const cands = [];
        if (v.getAttribute('src')) cands.push({ src: v.getAttribute('src'), type: mimeOf(v.getAttribute('src')) });
        v.querySelectorAll('source').forEach((s) => {
          cands.push({ src: s.getAttribute('src'), type: s.getAttribute('type') || mimeOf(s.getAttribute('src')) });
        });
        if (!cands.length) return;
        // a <source> error does not bubble, but a capturing listener on the
        // parent still sees it
        v.addEventListener('error', () => {
          if (v.networkState === 3 || (v.error && v.error.code === 4)) this.videoFallback(v, cands);
        }, true);
        const typed = cands.filter((c) => c.type);
        if (typed.length === cands.length && !typed.some((c) => v.canPlayType(c.type))) {
          this.videoFallback(v, cands);
        }
      },

      // Not a broken player: a card naming the format and offering the file.
      // Inline-styled, because the same module runs under the prototype, the
      // harness and the Zola build.
      videoFallback(v, cands) {
        const box = v.parentElement;
        if (!box || box.querySelector('[data-media-fallback]')) return;
        v.hidden = true;
        const card = document.createElement('div');
        card.setAttribute('data-media-fallback', '1');
        card.style.cssText = 'display:flex;align-items:flex-start;gap:16px;padding:18px 20px;';
        const icon = document.createElement('span');
        icon.className = 'material-symbols-outlined';
        icon.textContent = 'download';
        icon.style.cssText = 'font-size:30px;line-height:1;color:var(--tx3);';
        const body = document.createElement('div');
        body.style.cssText = 'min-width:0;';
        const head = document.createElement('strong');
        const names = cands.map((c) => (extOf(c.src) || 'video').toUpperCase())
          .filter((x, i, a) => a.indexOf(x) === i);
        head.textContent = 'This browser cannot play ' + names.join(' or ') + '.';
        head.style.cssText = 'display:block;font-size:14.5px;color:var(--tx);';
        const sub = document.createElement('span');
        sub.textContent = 'Download the file and open it in a player.';
        sub.style.cssText = 'display:block;margin-top:2px;font-size:13px;color:var(--tx3);';
        const links = document.createElement('div');
        links.style.cssText = 'display:flex;flex-wrap:wrap;gap:8px;margin-top:12px;';
        // styled inline rather than through .media-dl: the prototype has no
        // stylesheet, so a class-only button renders there as bare text — and
        // these buttons are the card's only affordance. Values match the
        // .media-dl rule in harness.css / _06-blocks.scss.
        const PILL = 'display:inline-flex;align-items:center;gap:5px;border:1px solid var(--bd);' +
          'border-radius:3px;padding:3px 9px;background:var(--bg);font-family:inherit;' +
          'font-size:11.5px;color:var(--tx2);text-decoration:none;cursor:pointer;';
        cands.forEach((c) => {
          const a = document.createElement('a');
          a.className = 'media-dl';
          a.style.cssText = PILL;
          a.href = c.src;
          a.setAttribute('download', '');
          const g = document.createElement('span');
          g.className = 'material-symbols-outlined';
          g.textContent = 'download';
          g.style.cssText = 'font-size:15px;line-height:1;';
          a.append(g, document.createTextNode((extOf(c.src) || 'file').toUpperCase()));
          a.addEventListener('mouseenter', () => { a.style.borderColor = 'var(--a)'; a.style.color = 'var(--a)'; });
          a.addEventListener('mouseleave', () => { a.style.borderColor = 'var(--bd)'; a.style.color = 'var(--tx2)'; });
          links.appendChild(a);
        });
        body.append(head, sub, links);
        card.append(icon, body);
        box.appendChild(card);
      }
    },
    render: function () {
      this.mountVideos();
    }
  });
})();
