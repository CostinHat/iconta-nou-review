// Service worker v3: JS/CSS/imagini merg DIRECT la server (prospetimea o decide serverul prin antete).
// SW pastreaza doar fallback offline pentru navigare. Bump-ul de versiune curata cache-urile vechi la activare.
// [17.5-A5, AC733] aria lui e radacina aplicatiei („/”): se inregistreaza din index.html cu `scope: "/"`, iar serverul trimite pe
// /static/sw.js antetul `Service-Worker-Allowed: /` (main.py, `_StaticNoCache`). Pana la A5 aria era /static/, deci navigarea la „/” nu
// trecea prin el si fallbackul offline nu lucra niciodata. La navigarea fara retea intoarce documentul offline (static/offline.html).
const CACHE = "iconta-v3";
const OFFLINE = "/static/offline.html";
self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll([OFFLINE])));
  self.skipWaiting();
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) =>
    Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET") return;
  if (e.request.mode === "navigate") {
    e.respondWith(fetch(e.request).catch(() => caches.match(OFFLINE)));
  }
  // restul cererilor: netratate de SW -> browser + server, fara cache paralel
});
