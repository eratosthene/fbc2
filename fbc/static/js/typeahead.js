// The Units list's search box (#296): as you type, the Units whose artist,
// title or name have every word, optionally in one Storage Box, each linking to
// its page, with buttons for its Edit page, Pictures and eBay Draft. The same matching as the Point of Sale's search; the server does it.
// Only Units the list below would show, given its filters (#314).
(function () {
  var root = document.getElementById("typeahead");
  if (!root) return;
  var url = root.getAttribute("data-url");
  var input = document.getElementById("typeahead-q");
  var box = document.getElementById("typeahead-box");
  var results = document.getElementById("typeahead-results");
  var timer = null;
  var latest = 0;

  function add(parent, tag, value, cls) {
    var el = document.createElement(tag);
    el.textContent = value;
    if (cls) el.className = cls;
    parent.appendChild(el);
    return el;
  }
  function describe(u) {
    return [u.pressing, u.grades, u.box, u.lot, u.price == null ? "" : "$" + Number(u.price).toFixed(2)]
      .filter(Boolean).join(" · ");
  }
  function show(units, searched) {
    results.textContent = "";
    if (!units.length && searched) {
      add(results, "div", "No Units found.", "list-group-item text-muted");
      return;
    }
    units.forEach(function (u) {
      // A card, not one big link: it has buttons of its own, and a link can't
      // hold another link.
      var row = document.createElement("div");
      row.className = "list-group-item typeahead-card";
      var main = document.createElement("a");
      main.className = "typeahead-main";
      main.href = u.url;
      add(main, "b", u.artist + " – " + u.title);
      if (u.sold) add(main, "span", " sold", "label label-default typeahead-sold");
      add(main, "div", "#" + u.id + " · " + describe(u), "text-muted");
      row.appendChild(main);
      var buttons = add(row, "div", "", "typeahead-buttons");
      [["Edit", u.edit_url], ["Pictures", u.pictures_url], ["eBay Draft", u.draft_url]]
        .forEach(function (b) {
          if (!b[1]) return;
          var link = add(buttons, "a", b[0], "btn btn-default");
          link.href = b[1];
        });
      results.appendChild(row);
    });
  }
  // The list's own filters (Search panel, Show archived) are in this page's
  // address. They go to the server with each search, so it only finds Units
  // the list below would show.
  function listFilters() {
    var kept = new URLSearchParams();
    new URLSearchParams(window.location.search).forEach(function (value, key) {
      if (key.indexOf("_flt_") === 0 || key === "archived") kept.append(key, value);
    });
    return kept;
  }
  var note = document.getElementById("typeahead-note");
  if (note && Array.from(listFilters().keys()).some(function (k) { return k.indexOf("_flt_") === 0; })) {
    note.hidden = false;
  }
  function search() {
    var q = input.value.trim();
    var b = box.value;
    if (!q && !b) { latest++; show([], false); return; }
    var mine = ++latest;
    var params = listFilters();
    params.set("q", q);
    params.set("box", b);
    fetch(url + "?" + params.toString(), { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        // A slow answer to an older search must not replace a newer one.
        if (mine === latest) { show(d.units || [], true); fit(); }
      })
      .catch(function () {
        if (mine === latest) {
          results.textContent = "";
          add(results, "div", "Couldn't search. Check your signal.", "list-group-item text-danger");
        }
      });
  }
  function soon() { clearTimeout(timer); timer = setTimeout(search, 250); }

  // On a phone the keyboard covers the lower half of the screen, and the
  // results are below the box. So the box is scrolled to the top when the
  // keyboard opens, and the results list is only as tall as the room above it
  // and scrolls inside itself. Enter closes the keyboard. This is the Point of
  // Sale's approach (static/js/pos.js), left alone there; only for a touch
  // screen, so a desktop page doesn't jump when the box is clicked.
  var touchScreen = window.matchMedia && window.matchMedia("(pointer: coarse)").matches;
  var viewport = window.visualViewport;
  function viewHeight() { return viewport ? viewport.height : window.innerHeight; }
  function fit() {
    var room = viewHeight() - results.getBoundingClientRect().top - 12;
    results.style.maxHeight = Math.max(room, 120) + "px";
    results.style.overflowY = "auto";
  }
  function lift() {
    root.scrollIntoView({ block: "start" });
    fit();
  }
  if (touchScreen) {
    // Only lift when the keyboard opens (the screen gets much shorter), and
    // never while a finger is down: the address bar sliding away fires the
    // same events, and lifting then made the page jump.
    var touching = false, lastView = viewHeight();
    document.addEventListener("touchstart", function () { touching = true; }, { passive: true });
    ["touchend", "touchcancel"].forEach(function (name) {
      document.addEventListener(name, function () { touching = false; }, { passive: true });
    });
    if (viewport) {
      viewport.addEventListener("resize", function () {
        var view = viewHeight(), opened = lastView - view > 150;
        lastView = view;
        if (opened && !touching) lift(); else fit();
      });
    }
    input.addEventListener("focus", function () { if (!touching) setTimeout(lift, 300); });
  }
  input.addEventListener("keydown", function (e) {
    if (e.key === "Enter") { e.preventDefault(); input.blur(); }
  });

  input.addEventListener("input", soon);
  box.addEventListener("change", search);
})();
