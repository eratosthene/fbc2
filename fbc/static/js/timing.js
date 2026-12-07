// A line of timings in the footer, for finding out why a page is slow (#314).
// Only on a page whose server turned timing on (SHOW_TIMING, or Dev Mode).
// It reads the browser's own timings of this page load, plus the server's
// Server-Timing header, so a cold open of the installed app can be told apart
// from a slow server: the server's part, the service worker waking up, and the
// network and everything else before the first byte.
(function () {
  var box = document.getElementById("fbc-timing");
  if (!box || !window.performance || !performance.getEntriesByType) return;

  function secs(ms) {
    return (ms / 1000).toFixed(2) + " s";
  }

  function show() {
    var nav = performance.getEntriesByType("navigation")[0];
    if (!nav) return;
    var server = {};
    (nav.serverTiming || []).forEach(function (e) {
      server[e.name] = e;
    });
    var firstByte = nav.responseStart - nav.startTime;
    var parts = ["First byte after " + secs(firstByte)];
    var inside = [];
    if (server.total) inside.push("server " + secs(server.total.duration));
    if (nav.workerStart > 0 && nav.fetchStart >= nav.workerStart) {
      inside.push("service worker " + secs(nav.fetchStart - nav.workerStart));
    }
    if (server.total) {
      var other = firstByte - server.total.duration - (nav.workerStart > 0 ? nav.fetchStart - nav.workerStart : 0);
      inside.push("network and other " + secs(Math.max(other, 0)));
    }
    if (inside.length) parts[0] += " (" + inside.join(", ") + ")";
    if (nav.loadEventEnd > 0) {
      parts.push("then " + secs(nav.loadEventEnd - nav.responseStart) + " to finish loading");
    }
    var facts = [];
    if (server.first) facts.push(server.first.duration ? "first request of its worker" : "worker already running");
    if (server.worker_age) facts.push("worker up " + Math.round(server.worker_age.duration / 1000) + " s");
    if (server.db_queries && server.db) {
      facts.push(server.db_queries.description + " queries took " + secs(server.db.duration) + " in the database");
    }
    if (server.units) facts.push(server.units.description + " Units");
    if (server.sales_receipts) facts.push(server.sales_receipts.description + " Sales Receipts");
    var skip = { total: 1, first: 1, worker_age: 1, units: 1, sales_receipts: 1, db: 1, db_queries: 1 };
    var slow = (nav.serverTiming || [])
      .filter(function (e) { return !skip[e.name] && e.duration > 0; })
      .sort(function (a, b) { return b.duration - a.duration; })
      .slice(0, 4)
      .map(function (e) { return e.name + " " + Math.round(e.duration) + " ms"; });
    var text = parts.join(", ") + ".";
    if (facts.length) text += " " + facts.join(", ") + ".";
    if (slow.length) text += " Slowest: " + slow.join(", ") + ".";
    // The home page's cards come after the page (home-cards.js): when the last
    // one arrived, and how long the server took over each request for them.
    var cards = window.fbcCards;
    if (cards) {
      var asked = (performance.getEntriesByType("resource") || [])
        .filter(function (e) { return e.name.indexOf("/homecards") >= 0; })
        .map(function (e) {
          var total = (e.serverTiming || []).filter(function (t) { return t.name === "total"; })[0];
          var which = decodeURIComponent((e.name.split("cards=")[1] || "")).split(",")[0];
          return which + " " + (total ? secs(total.duration) : "?") + " on the server, in " + secs(e.responseEnd - e.startTime);
        });
      if (cards.done + cards.failed < cards.total) text += " Cards still loading.";
      else if (cards.done) text += " Last card in at " + secs(cards.last) + " after the page was asked for.";
      if (cards.failed) text += " " + cards.failed + " card request" + (cards.failed === 1 ? "" : "s") + " failed.";
      if (asked.length) text += " Card requests (first card of each): " + asked.join("; ") + ".";
    }
    box.textContent = text;
  }

  // The page's own load time is only known once it has finished loading.
  if (document.readyState === "complete") setTimeout(show, 0);
  else window.addEventListener("load", function () { setTimeout(show, 0); });
  // And again as each group of cards arrives.
  window.addEventListener("fbc:cards", function () { setTimeout(show, 0); });
})();
