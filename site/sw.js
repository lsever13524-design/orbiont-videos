// Minimal service worker so phones offer "Install app". Always goes to the network (fresh videos and data).
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', () => {});
