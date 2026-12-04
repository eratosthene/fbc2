// Registers the service worker (#303) and shows a "New version" bar when a new
// one is waiting. Nothing reloads until the bar is tapped, so an open page, and
// a half-built cart, are never replaced by surprise. A browser with no service
// worker support, or a page that isn't HTTPS or localhost, is left as it was.
(function () {
  if (!("serviceWorker" in navigator) || !window.isSecureContext) return;

  var refreshing = false;
  navigator.serviceWorker.addEventListener("controllerchange", function () {
    // Only after the bar was tapped. The worker also takes control the first
    // time it's installed, which must not reload the page.
    if (refreshing) location.reload();
  });

  function offer(worker) {
    if (document.getElementById("fbc-update")) return;
    var bar = document.createElement("div");
    bar.id = "fbc-update";
    bar.setAttribute("role", "status");
    var button = document.createElement("button");
    button.type = "button";
    button.textContent = "New version. Tap to refresh";
    button.addEventListener("click", function () {
      refreshing = true;
      worker.postMessage("skip-waiting");
    });
    bar.appendChild(button);
    document.body.appendChild(bar);
    // The bar is fixed to the bottom: this makes room for it (fbc.css), so it
    // doesn't hide the footer or the Ship bar.
    document.documentElement.classList.add("fbc-update-shown");
  }

  function watch(registration) {
    // One already waiting: the page was opened while an update was installed.
    if (registration.waiting && navigator.serviceWorker.controller) {
      offer(registration.waiting);
    }
    registration.addEventListener("updatefound", function () {
      var worker = registration.installing;
      if (!worker) return;
      worker.addEventListener("statechange", function () {
        // "installed" with a controller is an update; without one, the first
        // install, which needs no bar.
        if (worker.state === "installed" && navigator.serviceWorker.controller) {
          offer(worker);
        }
      });
    });
  }

  window.addEventListener("load", function () {
    navigator.serviceWorker.register("/service-worker.js").then(watch).catch(function () {});
  });
})();
