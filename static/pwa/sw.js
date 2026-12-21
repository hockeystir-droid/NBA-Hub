// Celtics Hub service worker: keeps the page shell and the small images so the app opens instantly and still opens with no connection.
// Data is never cached here: every request to the API goes straight to the server, so you never see stale scores or stale sync data.
const V = "hub-v1", IMG = "hub-img-v1", IMG_MAX = 400;
self.addEventListener("install", e => {
  e.waitUntil(caches.open(V).then(c => c.add("/")).catch(() => {}).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V && k !== IMG).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
async function trim(cache) {
  const keys = await cache.keys();
  for (let i = 0; i < keys.length - IMG_MAX; i++) await cache.delete(keys[i]);
}
self.addEventListener("fetch", e => {
  const r = e.request;
  if (r.method !== "GET") return;
  const u = new URL(r.url);
  if (u.origin !== location.origin) return;
  if (r.mode === "navigate") {
    if (u.pathname !== "/") return;                       // only the app page itself is kept for offline use
    e.respondWith(fetch(r).then(res => {
      if (res.ok) { const copy = res.clone(); caches.open(V).then(c => c.put("/", copy)); }
      return res;
    }).catch(() => caches.match("/").then(x => x || new Response("You are offline and the app has not been opened yet.", { status: 503, headers: { "Content-Type": "text/plain" } }))));
    return;
  }
  const imgPath = /^\/static\/(logos|avatars|mascots|pwa)\//.test(u.pathname) || /^\/(logo|avatar|headshot)\b/.test(u.pathname);
  if (imgPath) {
    e.respondWith(caches.open(IMG).then(async c => {
      const hit = await c.match(r);
      const net = fetch(r).then(res => { if (res.ok) { c.put(r, res.clone()).then(() => trim(c)); } return res; }).catch(() => hit);
      return hit || net;
    }));
  }
});
