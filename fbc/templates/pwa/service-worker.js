// The service worker (#303), served at /service-worker.js by fbc/core/pwa.py.
// It keeps our own static files and one plain offline page, and nothing else:
// a page with data in it always comes from the server, never from here.
//
// The cache is named for the deploy, so a new deploy starts a new one and the
// old one is deleted once the new worker takes over. A new worker waits
// (no skipWaiting on install) until the page asks it to, from the "New
// version" bar (static/js/pwa.js), so an update never reloads a page by itself.
const REVISION = {{ revision|tojson }};
const DEPLOY = {{ deploy|tojson }};
const CACHE = "fbc-" + REVISION;
const OFFLINE = "/offline";

self.addEventListener("install", function (event) {
  event.waitUntil(
    caches.open(CACHE).then(function (cache) {
      return cache.add(new Request(OFFLINE, { cache: "reload" }));
    })
  );
});

self.addEventListener("activate", function (event) {
  event.waitUntil(
    caches.keys()
      .then(function (names) {
        return Promise.all(names.filter(function (name) {
          return name.indexOf("fbc-") === 0 && name !== CACHE;
        }).map(function (name) { return caches.delete(name); }));
      })
      .then(function () { return self.clients.claim(); })
  );
});

self.addEventListener("message", function (event) {
  if (event.data === "skip-waiting") self.skipWaiting();
});

function isStatic(url) {
  return url.pathname.indexOf("/static/") === 0 ||
    url.pathname.indexOf("/appbuilder/static/") === 0;
}

function remember(request, response) {
  if (response && response.ok) {
    var copy = response.clone();
    caches.open(CACHE).then(function (cache) { cache.put(request, copy); });
  }
  return response;
}

self.addEventListener("fetch", function (event) {
  var request = event.request;
  if (request.method !== "GET") return;
  var url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  if (isStatic(url)) {
    if (DEPLOY) {
      // The URL carries the deploy id, so a cached copy is the right one.
      event.respondWith(
        caches.match(request).then(function (hit) {
          return hit || fetch(request).then(function (r) { return remember(request, r); });
        })
      );
    } else {
      // A local run: always the files on disk, the cache only without signal.
      event.respondWith(
        fetch(request)
          .then(function (r) { return remember(request, r); })
          .catch(function () { return caches.match(request); })
      );
    }
    return;
  }

  if (request.mode === "navigate") {
    // Pages: the network, and only if it can't be reached, the offline page.
    event.respondWith(
      fetch(request).catch(function () { return caches.match(OFFLINE); })
    );
  }
  // Everything else (the JSON routes, sync buttons, Save) goes straight to
  // the network, as if there were no worker.
});
