const SHELL_CACHE = 'apo-shell-v24';
const DATA_CACHE = 'apo-data-v24';
const REQUIRED_DATA_ASSETS = [
  './trees_pack.json'
];
const OPTIONAL_DATA_ASSETS = [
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
      caches.open(DATA_CACHE).then(async (cache) => {
        // Mandatory core dataset MUST succeed before SW can activate & purge prior version caches
        await cache.addAll(REQUIRED_DATA_ASSETS);
        await Promise.allSettled(OPTIONAL_DATA_ASSETS.map((asset) => cache.add(asset)));
      })
    ]).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((key) => (key.startsWith('apo-') || key.startsWith('ep-')) && key !== SHELL_CACHE && key !== DATA_CACHE)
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

  // stale-while-revalidate for trees_pack.json, cards_pack.json, gap_resolutions.json & lazy-mounted DLC packs
  const isDataAsset =
    url.pathname.endsWith('/trees_pack.json') ||
    url.pathname === '/trees_pack.json' ||
    url.pathname.includes('/dlc/dlc_') ||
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
      const cached =
        (await cache.match(req)) ||
        (url.search ? await cache.match(url.origin + url.pathname) : null) ||
        (url.search ? await cache.match(req, { ignoreSearch: true }) : null) ||
        (url.search && (url.pathname.endsWith('/') || url.pathname.endsWith('/index.html'))
          ? ((await cache.match('./index.html')) || (await cache.match('./')))
          : null);
      if (cached) return cached;
      return fetch(req);
    })
  );
});
