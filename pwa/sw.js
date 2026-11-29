// ReviewLens Progressive Web App (PWA) Service Worker
// Provides high-reliability caching for the PWA shell while never interfering with
// cross-origin Streamlit backend data streams, WebSockets, or POST mutations.

const VERSION = "v4";
const CACHE_NAME = "reviewlens-shell-" + VERSION;

const PRECACHE_ASSETS = [
  "./",
  "./index.html",
  "./config.js",
  "./manifest.webmanifest",
  "./offline.html",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./icons/icon-maskable-192.png",
  "./icons/icon-maskable-512.png",
  "./icons/apple-touch-icon.png",
  "./screenshots/screenshot-wide.png",
  "./screenshots/screenshot-narrow.png"
];

// Install: Precache shell assets and activate immediately
self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(PRECACHE_ASSETS);
    }).then(() => {
      return self.skipWaiting();
    })
  );
});

// Activate: Purge old cache versions and claim clients
self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.map((key) => {
          if (key !== CACHE_NAME) {
            console.log("[ServiceWorker] Purging legacy cache:", key);
            return caches.delete(key);
          }
        })
      );
    }).then(() => {
      return self.clients.claim();
    })
  );
});

// Message: Allow clients to prompt skipWaiting on update toast
self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") {
    self.skipWaiting();
  }
});

// Fetch: Strategy dispatch
self.addEventListener("fetch", (event) => {
  const req = event.request;

  // 1. Never intercept non-GET requests (POST, PUT, DELETE, OPTIONS)
  if (req.method !== "GET") {
    return;
  }

  const url = new URL(req.url);

  // 2. Never intercept WebSocket connections (ws://, wss://)
  if (url.protocol === "ws:" || url.protocol === "wss:") {
    return;
  }

  // 3. Never intercept or cache cross-origin requests (e.g. Streamlit app domain, APIs)
  if (url.origin !== self.location.origin) {
    return;
  }

  // 4. Critical: config.js MUST be Network-First with cache fallback
  // Ensures updates to APP_URL take effect immediately without iframe staleness
  if (url.pathname.endsWith("/config.js") || url.pathname.endsWith("config.js")) {
    event.respondWith(
      fetch(req)
        .then((networkRes) => {
          if (networkRes && networkRes.status === 200) {
            const clone = networkRes.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(req, clone));
          }
          return networkRes;
        })
        .catch(() => {
          return caches.match(req);
        })
    );
    return;
  }

  // 5. Navigation requests: Network-First with offline.html fallback
  if (req.mode === "navigate") {
    event.respondWith(
      fetch(req)
        .catch(() => {
          return caches.match(req).then((cached) => {
            if (cached) return cached;
            return caches.match("./offline.html");
          });
        })
    );
    return;
  }

  // 6. Static shell assets: Stale-While-Revalidate
  event.respondWith(
    caches.match(req).then((cachedResponse) => {
      const fetchPromise = fetch(req).then((networkResponse) => {
        if (networkResponse && networkResponse.status === 200) {
          const clone = networkResponse.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, clone));
        }
        return networkResponse;
      }).catch((err) => {
        // Network failure is acceptable if cache hit
        return null;
      });

      return cachedResponse || fetchPromise;
    })
  );
});
