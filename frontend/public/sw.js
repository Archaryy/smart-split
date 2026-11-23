// SmartSplit service worker: makes the app installable and lets it open offline.
//
// It caches only the app itself (HTML, JS, CSS, icons). Receipt uploads and OCR
// go to the API on another origin and are never cached - a receipt photo must
// never be served from, or stored in, a cache.

const CACHE = "smartsplit-v1";
const SHELL = [
    "/",
    "/manifest.webmanifest",
    "/favicon.svg",
    "/icon-192.png",
    "/icon-512.png"
];

self.addEventListener("install", (event) => {
    event.waitUntil(
        caches.open(CACHE).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting())
    );
});

self.addEventListener("activate", (event) => {
    event.waitUntil(
        caches
            .keys()
            .then((keys) => Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key))))
            .then(() => self.clients.claim())
    );
});

self.addEventListener("fetch", (event) => {
    const request = event.request;
    const url = new URL(request.url);

    // Only handle GETs for this site; leave the API and everything else alone.
    if (request.method !== "GET" || url.origin !== self.location.origin) return;

    // Pages: try the network so updates show up, fall back to the cached app shell offline.
    if (request.mode === "navigate") {
        event.respondWith(
            fetch(request)
                .then((response) => {
                    const copy = response.clone();
                    caches.open(CACHE).then((cache) => cache.put("/", copy));
                    return response;
                })
                .catch(() => caches.match("/"))
        );
        return;
    }

    // Static files (hashed bundles, icons): serve from cache, fill it on first use.
    event.respondWith(
        caches.match(request).then(
            (cached) =>
                cached ||
                fetch(request).then((response) => {
                    if (response.ok) {
                        const copy = response.clone();
                        caches.open(CACHE).then((cache) => cache.put(request, copy));
                    }
                    return response;
                })
        )
    );
});
