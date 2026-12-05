// Fills the search form's dropdowns that the page was drawn without (see
// LazySearchWidget in fbc/core/widgets.py).
//
// Flask-AppBuilder's filter script copies a field's HTML into a new row each
// time a filter is added, and into a row for each filter already applied. This
// watches for those rows, asks the view for the dropdown's options once per
// URL, and puts them in, keeping whatever the row had selected.
(function () {
  var form = document.getElementById("filter_form");
  if (!form || !window.jQuery) return;
  var fetched = {};

  function load(url) {
    if (!fetched[url]) {
      fetched[url] = fetch(url, { credentials: "same-origin" })
        .then(function (response) {
          if (!response.ok) throw new Error(response.status);
          return response.text();
        })
        .then(function (html) {
          var holder = document.createElement("div");
          holder.innerHTML = html;
          return holder.querySelectorAll("option");
        });
      // A failed load is tried again the next time the filter is added.
      fetched[url].catch(function () {
        delete fetched[url];
      });
    }
    return fetched[url];
  }

  function fill(select) {
    if (select.dataset.lazyState) return;
    select.dataset.lazyState = "loading";
    var kept = Array.prototype.map.call(select.selectedOptions, function (o) {
      return o.value;
    });
    load(select.dataset.lazyOptions).then(
      function (options) {
        select.textContent = "";
        options.forEach(function (option) {
          var copy = option.cloneNode(true);
          copy.selected = kept.indexOf(option.value) !== -1;
          select.appendChild(copy);
        });
        select.dataset.lazyState = "loaded";
        window.jQuery(select).trigger("change");
      },
      function () {
        delete select.dataset.lazyState;
      }
    );
  }

  function fillWithin(node) {
    if (node.nodeType !== 1) return;
    if (node.matches("select[data-lazy-options]")) fill(node);
    node.querySelectorAll("select[data-lazy-options]").forEach(fill);
  }

  new MutationObserver(function (changes) {
    changes.forEach(function (change) {
      change.addedNodes.forEach(fillWithin);
    });
  }).observe(form, { childList: true, subtree: true });
})();
