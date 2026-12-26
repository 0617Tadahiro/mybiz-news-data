// Hotel Insight service worker（/hotel/ 配下だけを担当）
const CACHE = "hotel-insight-v3";
const SHELL = ["./index.html", "./manifest.webmanifest", "./icon-192.png", "./icon-512.png"];
self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k.startsWith("hotel-insight-") && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const req = e.request; const url = new URL(req.url);
  const isHTML = req.mode === "navigate" || url.pathname.endsWith("/") || url.pathname.endsWith("index.html");
  const isData = url.pathname.endsWith("articles.json");
  const isArchive = url.pathname.includes("/archive/") && url.pathname.endsWith(".json")
                    && !url.pathname.endsWith("index.json");

  // 過去の記事＝一度取ったらキャッシュから出す（中身は変わらない）
  const isDict = url.pathname.includes("/dict/");   // 英語版の単語タップの辞書（直したら index.html の ?v= を上げる）
  if (isArchive || isDict) {
    e.respondWith(caches.match(req).then(m => m || fetch(req).then(r => {
      if (r.ok) { const cp = r.clone(); caches.open(CACHE).then(c => c.put(req, cp)); } return r;
    })));
    return;
  }
  if (isHTML || isData) {
    e.respondWith(fetch(req).then(r => { const cp = r.clone(); caches.open(CACHE).then(c => c.put(req, cp)); return r; })
      .catch(() => caches.match(req).then(m => m || caches.match("./index.html"))));
    return;
  }
  e.respondWith(caches.match(req).then(r => r || fetch(req)));
});
