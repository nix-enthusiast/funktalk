// embed — third-party players (YouTube, Vimeo, Dailymotion, Spotify, Apple
// Music, TikTok, SoundCloud) from a plain page URL.
//
// The author pastes the URL a reader would click; this file turns it into that
// provider's embed URL. Nothing is fetched to do it — no oEmbed round trip, no
// provider script — so a block costs one iframe and works offline in a build
// preview. A provider that is not recognised degrades to a link-out card
// rather than iframing an arbitrary page.
(function () {
  // height: a fixed pixel height (audio players are not 16/9 and stretch badly)
  // ratio: width/height for video, used to reserve space before load
  const P = [
    {
      name: 'YouTube',
      test: /(?:youtube\.com|youtu\.be|youtube-nocookie\.com)/i,
      url(u) {
        let id = '';
        let start = '';
        if (/youtu\.be$/i.test(u.hostname)) id = u.pathname.slice(1);
        else if (u.pathname.indexOf('/shorts/') === 0) id = u.pathname.slice(8);
        else if (u.pathname.indexOf('/embed/') === 0) id = u.pathname.slice(7);
        else if (u.pathname.indexOf('/live/') === 0) id = u.pathname.slice(6);
        else id = u.searchParams.get('v') || '';
        id = (id || '').split('/')[0];
        const t = u.searchParams.get('t') || u.searchParams.get('start');
        if (t) start = '&start=' + parseInt(t, 10);
        const list = u.searchParams.get('list');
        if (!id && list) return 'https://www.youtube-nocookie.com/embed/videoseries?list=' + encodeURIComponent(list);
        return id ? 'https://www.youtube-nocookie.com/embed/' + encodeURIComponent(id) + '?rel=0' + start : '';
      },
      ratio: 16 / 9
    },
    {
      name: 'Vimeo',
      test: /vimeo\.com/i,
      url(u) {
        const m = u.pathname.match(/(\d+)/);
        return m ? 'https://player.vimeo.com/video/' + m[1] : '';
      },
      ratio: 16 / 9
    },
    {
      name: 'Dailymotion',
      test: /(dailymotion\.com|dai\.ly)/i,
      url(u) {
        const id = /dai\.ly$/i.test(u.hostname)
          ? u.pathname.slice(1)
          : (u.pathname.match(/\/video\/([^/?#]+)/) || [])[1] || '';
        return id ? 'https://geo.dailymotion.com/player.html?video=' + encodeURIComponent(id) : '';
      },
      ratio: 16 / 9
    },
    {
      name: 'Spotify',
      test: /spotify\.com/i,
      url(u) {
        const m = u.pathname.match(/\/(track|album|playlist|episode|show|artist)\/([^/?#]+)/);
        return m ? 'https://open.spotify.com/embed/' + m[1] + '/' + m[2] : '';
      },
      // Spotify's own player is a fixed-height card: a track is one row, a
      // list needs the queue
      height(u) { return /\/track\//.test(u.pathname) ? 152 : /\/episode\//.test(u.pathname) ? 232 : 352; }
    },
    {
      name: 'Apple Music',
      test: /music\.apple\.com/i,
      url(u) { return 'https://embed.music.apple.com' + u.pathname + (u.search || ''); },
      height(u) { return u.searchParams.get('i') ? 175 : 450; }
    },
    {
      name: 'TikTok',
      test: /tiktok\.com/i,
      url(u) {
        const m = u.pathname.match(/\/video\/(\d+)/) || u.pathname.match(/^\/(\d{6,})/);
        return m ? 'https://www.tiktok.com/embed/v2/' + m[1] : '';
      },
      ratio: 9 / 16,
      max: 740
    },
    {
      name: 'SoundCloud',
      test: /soundcloud\.com/i,
      url(u) { return 'https://w.soundcloud.com/player/?url=' + encodeURIComponent(u.href) + '&visual=false'; },
      height() { return 166; }
    }
  ];

  window.FunkTalk.add({
    name: 'embed',
    methods: {
      embedFor(href) {
        let u;
        try { u = new URL(href, location.href); } catch (err) { return null; }
        for (let i = 0; i < P.length; i++) {
          if (!P[i].test.test(u.hostname)) continue;
          const src = P[i].url(u);
          if (!src) return null;
          return {
            name: P[i].name,
            src: src,
            ratio: P[i].ratio || 0,
            max: P[i].max || 0,
            height: P[i].height ? P[i].height(u) : 0
          };
        }
        return null;
      },
      mountEmbeds() {
        document.querySelectorAll('[data-embed]').forEach((fig) => {
          const target = fig.querySelector('[data-embed-target]');
          if (!target || fig.dataset.embedDone) return;
          fig.dataset.embedDone = '1';
          const href = fig.getAttribute('data-embed');
          const info = this.embedFor(href);
          const tag = fig.querySelector('[data-embed-tag]');

          if (!info) {
            // an unknown provider is a link, not an iframe: embedding an
            // arbitrary page in the article frame is neither safe nor useful
            if (tag) tag.textContent = 'link';
            target.innerHTML = '<a class="embed-out" href="' + href + '" rel="noopener" target="_blank">' +
              '<span class="material-symbols-outlined">open_in_new</span>' +
              '<span>' + href.replace(/^https?:\/\//, '') + '</span></a>';
          } else {
            if (tag) tag.textContent = info.name.toLowerCase();
            const box = document.createElement('div');
            box.className = 'embed-frame';
            const h = parseInt(fig.getAttribute('data-height') || '', 10) || info.height;
            if (h) box.style.height = h + 'px';
            else {
              box.style.aspectRatio = String(info.ratio || 16 / 9);
              if (info.max) box.style.maxHeight = info.max + 'px';
            }
            const f = document.createElement('iframe');
            f.src = info.src;
            f.loading = 'lazy';
            f.title = info.name + ' embed';
            f.setAttribute('frameborder', '0');
            f.setAttribute('referrerpolicy', 'strict-origin-when-cross-origin');
            f.setAttribute('allow', 'accelerometer; autoplay; clipboard-write; encrypted-media; fullscreen; picture-in-picture');
            f.setAttribute('allowfullscreen', '');
            box.appendChild(f);
            target.appendChild(box);
          }

          // the copy button carries its own URL (the component's copy=""), so a
          // block with nothing to hand over simply has no button
          const btn = fig.querySelector('[data-act="embed-copy"]');
          const link = fig.getAttribute('data-copy');
          if (btn && link) btn.addEventListener('click', () => this.copyText(link, btn, 'Link copied'));
        });
      }
    },
    render: function () { this.mountEmbeds(); }
  });
})();
