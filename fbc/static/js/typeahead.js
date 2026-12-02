// The Units list's search box (#296): as you type, the Units whose artist,
// title or name have every word, optionally in one Storage Box, each linking to
// its page. The same matching as the Point of Sale's search; the server does it.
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
    return [u.pressing, u.grades, u.box, u.price == null ? "" : "$" + Number(u.price).toFixed(2)]
      .filter(Boolean).join(" · ");
  }
  function show(units, searched) {
    results.textContent = "";
    if (!units.length && searched) {
      add(results, "div", "No Units found.", "list-group-item text-muted");
      return;
    }
    units.forEach(function (u) {
      var row = document.createElement("a");
      row.className = "list-group-item";
      row.href = u.url;
      add(row, "b", u.artist + " – " + u.title);
      if (u.sold) add(row, "span", " sold", "label label-default typeahead-sold");
      add(row, "div", "#" + u.id + " · " + describe(u), "text-muted");
      results.appendChild(row);
    });
  }
  function search() {
    var q = input.value.trim();
    var b = box.value;
    if (!q && !b) { latest++; show([], false); return; }
    var mine = ++latest;
    var query = "?q=" + encodeURIComponent(q) + "&box=" + encodeURIComponent(b);
    fetch(url + query, { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        // A slow answer to an older search must not replace a newer one.
        if (mine === latest) show(d.units || [], true);
      })
      .catch(function () {
        if (mine === latest) {
          results.textContent = "";
          add(results, "div", "Couldn't search. Check your signal.", "list-group-item text-danger");
        }
      });
  }
  function soon() { clearTimeout(timer); timer = setTimeout(search, 250); }

  input.addEventListener("input", soon);
  box.addEventListener("change", search);
})();
