// Only for hosts that cannot send headers, such as GitHub Pages. Browsers share memory
// between a page and its workers, which sleep() and input() need, if these two are there.
onfetch = event => {
  if (new URL(event.request.url).origin !== location.origin || event.request.method !== "GET") return;
  event.respondWith(fetch(event.request).then(reply => {
    if (!reply.status || reply.redirected) return reply;
    const headers = new Headers(reply.headers);
    headers.set("Cross-Origin-Opener-Policy", "same-origin");
    headers.set("Cross-Origin-Embedder-Policy", "require-corp");
    return new Response([204, 304].includes(reply.status) ? null : reply.body, { status: reply.status, statusText: reply.statusText, headers });
  }));
};
oninstall = () => skipWaiting();
onactivate = event => event.waitUntil(clients.claim());
