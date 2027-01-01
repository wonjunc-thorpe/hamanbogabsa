const CACHE_NAME = 'bogapsa-app-v74';
const CORE_ASSETS = [
  './',
  './index.html',
  './gallery.html',
  './manifest.json',
  './icons/icon-192.png',
  './icons/icon-512.png',
  './집착의_무서움_보갑사_법문집-v10.html',
  './자승자박의_업_보갑사_법문집-v8.html',
  './평상심이_도다_보갑사_법문집-v3.html',
  './평상심이_도다_2_보갑사_법문집.html',
  './평상심이_도다_3_보갑사_법문집.html',
  './평상심이_도다_4_보갑사_법문집.html',
  './평상심이_도다_5_보갑사_법문집.html',
  './평상심이_도다_6_보갑사_법문집.html',
  './평상심이_도다_7_보갑사_법문집.html',
  './절에_안_다녀야_복이_된다_보갑사_법문집.html',
  './살아서_지옥에_사는_사람들_보갑사_법문집.html',
  './비워야_채워진다_보갑사_법문집.html',
  './vol13_jangae.html',
  './vol14_chamdaun_gongyang.html',
  './en/index.html',
  './en/gallery.html',
  './en/vol1_the_danger_of_attachment.html',
  './en/vol2_the_karma_of_binding_oneself.html',
  './en/vol3_ordinary_mind_is_the_way.html',
  './en/vol4_ordinary_mind_is_the_way_2.html',
  './en/vol5_ordinary_mind_is_the_way_3.html',
  './en/vol6_ordinary_mind_is_the_way_4.html',
  './en/vol7_ordinary_mind_is_the_way_5.html',
  './en/vol8_ordinary_mind_is_the_way_6.html',
  './en/vol9_ordinary_mind_is_the_way_7.html',
  './en/vol10_not_going_to_the_temple_brings_true_blessing.html',
  './en/vol12_empty_to_be_filled.html',
  './en/vol13_see_the_hindrances_within.html'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) =>
        Promise.allSettled(
          CORE_ASSETS.map((u) =>
            fetch(encodeURI(u), { cache: 'no-cache' })
              .then((resp) => (resp && resp.ok ? cache.put(encodeURI(u), resp) : null))
              .catch(() => null)
          )
        )
      )
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') return;
  const url = new URL(event.request.url);
  const pathLower = url.pathname.toLowerCase();
  if (pathLower.endsWith('.wav') || pathLower.endsWith('.mp3') || pathLower.endsWith('.m4a')) {
    return;
  }
  if (event.request.mode === 'navigate' || pathLower.endsWith('.html') || pathLower.endsWith('.json') || pathLower.includes('/photos/')) {
    event.respondWith(
      fetch(event.request, { cache: 'no-cache' }).then((resp) => {
        if (resp && resp.status === 200) {
          const copy = resp.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy));
        }
        return resp;
      }).catch(() => caches.match(event.request).then((c) => c || caches.match('./index.html')))
    );
    return;
  }
  event.respondWith(
    caches.match(event.request).then((cached) => {
      if (cached) return cached;
      return fetch(event.request).then((resp) => {
        if (resp && resp.status === 200 && resp.type === 'basic') {
          const copy = resp.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy));
        }
        return resp;
      });
    })
  );
});
