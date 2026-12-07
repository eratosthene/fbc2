// Fills the home page's cards (#314). The page draws at once with a placeholder
// for each card (index.html); this asks /homecards for their HTML, a request
// for each group of cards that share their figures (data-group), side by side,
// and puts each card's HTML in its placeholder. A card that is empty and has
// hide_when_empty leaves the page. A request that fails leaves "Couldn't load,
// tap to retry" in its cards; a tap asks again.
(function () {
  var script = document.currentScript;
  var url = script && script.getAttribute("data-url");
  var cards = document.querySelectorAll("#home-cards .home-card[data-group]");
  if (!url || !cards.length || !window.fetch) return;

  var groups = {};
  Array.prototype.forEach.call(cards, function (card) {
    var name = card.getAttribute("data-group");
    (groups[name] = groups[name] || []).push(card);
  });

  // For the footer's timings (timing.js): when the last card came in.
  var progress = (window.fbcCards = { total: Object.keys(groups).length, done: 0, last: 0, failed: 0 });
  function noteProgress(ok) {
    if (ok) {
      progress.done += 1;
      progress.last = performance.now();
    }
    window.dispatchEvent(new Event("fbc:cards"));
  }

  function setStatus(card, text, retry) {
    var content = card.querySelector(".home-card-content");
    var old = content.querySelector(".home-card-status");
    if (old) old.parentNode.removeChild(old);
    var p = document.createElement("p");
    p.className = "home-card-status";
    if (retry) {
      var button = document.createElement("button");
      button.type = "button";
      button.className = "btn btn-sm btn-default";
      button.textContent = text;
      button.addEventListener("click", retry);
      p.appendChild(button);
    } else {
      p.className += " text-muted";
      p.textContent = text;
    }
    content.appendChild(p);
  }

  function fill(list, html) {
    var holder = document.createElement("template");
    holder.innerHTML = html;
    list.forEach(function (card) {
      var piece = holder.content.querySelector('[data-card="' + card.getAttribute("data-key") + '"]');
      if (!piece) throw new Error("card missing from the answer");
      if (piece.getAttribute("data-visible") === "0") {
        card.parentNode.removeChild(card);
        return;
      }
      card.querySelector(".home-card-content").innerHTML = piece.innerHTML;
      card.classList.remove("home-card-loading", "home-card-failed");
    });
  }

  function load(list) {
    var keys = list.map(function (card) { return card.getAttribute("data-key"); });
    list.forEach(function (card) {
      card.classList.add("home-card-loading");
      card.classList.remove("home-card-failed");
      setStatus(card, "Loading…");
    });
    // no-store: a card is never from the browser's cache (the service worker
    // already leaves this route alone).
    fetch(url + "?cards=" + encodeURIComponent(keys.join(",")), {
      credentials: "same-origin",
      cache: "no-store",
    })
      .then(function (r) {
        // A signed-out session is redirected to the login page, which is a 200.
        if (!r.ok || r.redirected) throw new Error("HTTP " + r.status);
        return r.text();
      })
      .then(function (html) {
        fill(list, html);
        noteProgress(true);
      })
      .catch(function () {
        list.forEach(function (card) {
          card.classList.add("home-card-failed");
          setStatus(card, "Couldn’t load, tap to retry", function () { load(list); });
        });
        progress.failed += 1;
        noteProgress(false);
      });
  }

  Object.keys(groups).forEach(function (name) { load(groups[name]); });
})();
