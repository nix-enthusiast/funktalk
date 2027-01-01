// libs — fetches the heavy third-party libraries only when the page contains
// the block that needs them. Loading all four in <head> cost every page a
// megabyte-plus of JS (viz-standalone) for content most pages do not have.
//
// Each module already tolerates its library arriving late: runModules() is
// re-run on load, and the modules guard their own work with a render key.
(function () {
  const L = (window.FunkTalk = window.FunkTalk || {});
  // read through to window.FunkTalk.libs on every call: capturing it here
  // breaks if anything reassigns window.FunkTalk after this file runs
  const url = (name) => ((window.FunkTalk && window.FunkTalk.libs) || {})[name];
  const loaded = {};

  function script(src) {
    if (!src) return Promise.reject(new Error('no url'));
    if (loaded[src]) return loaded[src];
    loaded[src] = new Promise((res, rej) => {
      const s = document.createElement('script');
      s.src = src;
      s.async = true;
      s.onload = res;
      s.onerror = () => rej(new Error('failed to load ' + src));
      document.head.appendChild(s);
    });
    return loaded[src];
  }

  function stylesheet(href) {
    if (!href || loaded[href]) return;
    loaded[href] = true;
    const l = document.createElement('link');
    l.rel = 'stylesheet';
    l.href = href;
    document.head.appendChild(l);
  }

  // re-run the pipeline so the module that was waiting can paint
  function repaint() {
    if (L.host && L.host.runModules) {
      L.host.mathForce = true;
      L.host.runModules();
    }
  }

  // exposed for search.js, which loads elasticlunr on first use
  L.ensure = function (name) {
    if (name === 'lunr' && window.elasticlunr) return Promise.resolve();
    return script(url(name)).then(repaint);
  };

  const art = document.querySelector('article');
  const hasMath = art && /\\\(|\\\[|\$\$/.test(art.textContent || '');

  // the hook is data-dot (see js/graphviz.js), not data-graph
  if (document.querySelector('[data-dot]')) L.ensure('viz').catch(() => {});
  if (document.querySelector('[data-chart]')) {
    stylesheet(url('uplotCss'));
    L.ensure('uplot').catch(() => {});
  }
  if (hasMath) L.ensure('mathjax').catch(() => {});
})();
