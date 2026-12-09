const CACHE_NAME = 'bogapsa-app-v5';
const CORE_ASSETS = [
  './',
  './index.html',
  './manifest.json',
  './icons/icon-192.png',
  './icons/icon-512.png',
  './집착의_무서움_보갑사_법문집-v10.html',
  './자승자박의_업_보갑사_법문집-v7.html',
  './평상심이_도다_보갑사_법문집-v3.html',
  './평상심이_도다_2_보갑사_법문집.html'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(CORE_ASSETS.map((u) => encodeURI(u))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') return;
  const url = new URL(event.request.url);

  // 오디오 파일은 모바일 탐색(시킹)이 끊기지 않도록 네트워크 직접 요청
  if (url.pathname.endsWith('.wav') || url.pathname.endsWith('.mp3')) {
    return;
  }

  // 네트워크 우선(Network-First): 온라인이면 항상 최신 파일을 즉시 불러오고 캐시 갱신, 오프라인이면 캐시 사용
  event.respondWith(
    fetch(event.request, { cache: 'no-cache' })
      .then((resp) => {
        if (resp && resp.status === 200 && resp.type === 'basic') {
          const copy = resp.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy));
        }
        return resp;
      })
      .catch(() => caches.match(event.request).then((cached) => cached || caches.match('./index.html')))
  );
});
