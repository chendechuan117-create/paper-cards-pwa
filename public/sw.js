const SHELL_CACHE = 'apo-shell-v20';
const DATA_CACHE = 'apo-data-v20';
const DATA_ASSETS = [
  './cards_pack.json',
  './gap_resolutions.json'
];
const SHELL_ASSETS = [
  './',
  './index.html',
  './styles.css',
  './app.js',
  './manifest.json',
  './icon.svg',
  './icon-192.png',
  './icon-512.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    Promise.all([
      caches.open(SHELL_CACHE).then((cache) => cache.addAll(SHELL_ASSETS)),
      caches.open(DATA_CACHE).then((cache) =>
        Promise.allSettled(DATA_ASSETS.map((asset) => cache.add(asset)))
      )
    ])
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((key) => key !== SHELL_CACHE && key !== DATA_CACHE)
          .map((key) => caches.delete(key))
      )
    ).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  // stale-while-revalidate for cards_pack.json & gap_resolutions.json
  const isDataAsset =
    url.pathname.endsWith('/cards_pack.json') ||
    url.pathname === '/cards_pack.json' ||
    url.pathname.endsWith('/gap_resolutions.json') ||
    url.pathname === '/gap_resolutions.json';
  if (isDataAsset) {
    event.respondWith(
      caches.open(DATA_CACHE).then(async (cache) => {
        const cached = await cache.match(req);
        const networkPromise = fetch(req)
          .then((resp) => {
            if (resp && resp.ok) {
              cache.put(req, resp.clone());
            }
            return resp;
          })
          .catch(() => cached);
        return cached || networkPromise;
      })
    );
    return;
  }

  // App Shell network-first with 3.5s offline fallback (prevents HTML vs CSS/JS split-version skew!)
  event.respondWith(
    caches.open(SHELL_CACHE).then(async (cache) => {
      try {
        const ctrl = new AbortController();
        const timer = setTimeout(() => ctrl.abort(), 3500);
        const resp = await fetch(req, { cache: 'no-cache', signal: ctrl.signal });
        clearTimeout(timer);
        if (resp && resp.ok) {
          cache.put(req, resp.clone());
          return resp;
        }
      } catch {
        // Offline or slow tunnel -> fallback to cached shell
      }
      const cached = await cache.match(req);
      if (cached) return cached;
      return fetch(req);
    })
  );
});
