// const CACHE_NAME = 'my-pwa-cache-v1';
// const ASSETS = [
//   '/',
//   '/index.html',
//   '/static/css/main.css',
//   '/static/js/bundle.js',
//   // Добавьте остальные ресурсы, которые нужно кэшировать
// ];

// self.addEventListener('install', evt => {
//   evt.waitUntil(
//     caches.open(CACHE_NAME)
//       .then(cache => cache.addAll(ASSETS))
//       .then(() => self.skipWaiting())
//   );
// });

// self.addEventListener('activate', evt => {
//   evt.waitUntil(
//     caches.keys().then(keys =>
//       Promise.all(
//         keys.map(key => {
//           if (key !== CACHE_NAME) return caches.delete(key);
//         })
//       )
//     )
//   );
//   self.clients.claim();
// });

// self.addEventListener('fetch', evt => {
//   evt.respondWith(
//     caches.match(evt.request).then(cachedRes =>
//       cachedRes || fetch(evt.request)
//     )
//   );
// });
