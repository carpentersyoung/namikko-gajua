const CACHE = "namikko-gajua-v1.5.2-20261224";
const ASSETS = ["./", "./index.html", "./map-yeongmok.html", "./manifest.json", "./icon-192.png", "./icon-512.png", "./hero-sea.jpg"];
self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(ASSETS)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});
self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET") return;
  /* 외부 API(중계 Worker·Open-Meteo 등) 응답은 SW가 가로채거나 캐시하지 않는다.
     (오류 응답이 캐시에 남아 재시도를 막던 문제 방지 — v1.4.11) */
  if (new URL(e.request.url).origin !== self.location.origin) return;
  e.respondWith(
    fetch(e.request)
      .then((res) => {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(e.request, copy)).catch(() => {});
        }
        return res;
      })
      .catch(() => caches.match(e.request).then((r) => r || caches.match("./index.html")))
  );
});
