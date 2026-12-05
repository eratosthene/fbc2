// Fills the search form's dropdowns that the page was drawn without (see
// LazySearchWidget in fbc/core/widgets.py).
//
// Two kinds. A select with data-lazy-options gets every option in one request.
// A select with data-remote-options (a big table) becomes a search-as-you-type
// Select2 box that asks the view for matches, a page at a time, as you type.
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

  // The labels of values already chosen (a filter applied by the URL), which
  // the page could only draw as the raw value.
  function showLabels(select, url) {
    var chosen = Array.prototype.map.call(select.selectedOptions, function (o) {
      return o.value;
    });
    if (!chosen.length) return;
    var query = chosen
      .map(function (value) {
        return "ids=" + encodeURIComponent(value);
      })
      .join("&");
    fetch(url + "?" + query, { credentials: "same-origin" })
      .then(function (response) {
        if (!response.ok) throw new Error(response.status);
        return response.json();
      })
      .then(function (data) {
        data.results.forEach(function (item) {
          Array.prototype.forEach.call(select.options, function (option) {
            // Select2 keeps what it read from an option, so the option is
            // replaced rather than renamed.
            if (option.value === item.id && option.text !== item.text) {
              option.replaceWith(new Option(item.text, item.id, true, option.selected));
            }
          });
        });
        window.jQuery(select).trigger("change");
      })
      .catch(function () {
        // The raw value stays: still the right filter, just not as readable.
      });
  }

  var counter = 0;

  function ajaxSelect2(select) {
    var $select = window.jQuery(select);
    try {
      if ($select.data("select2")) $select.select2("destroy");
    } catch (e) {
      // Already taken down by a row with the same id.
    }
    // The rows of one column are copies of one field, with one id, and Select2
    // keeps its state by id: a second row would take down the first's box.
    if (!select.dataset.remoteId) {
      select.dataset.remoteId = ++counter;
      select.id = select.id + "-" + select.dataset.remoteId;
    }
    $select.select2({
      placeholder: "Select Value",
      allowClear: true,
      theme: "bootstrap",
      ajax: {
        url: select.dataset.remoteOptions,
        dataType: "json",
        delay: 250,
        cache: true,
        data: function (params) {
          return { q: params.term || "", page: params.page || 1 };
        },
        processResults: function (data) {
          return { results: data.results, pagination: data.pagination };
        },
      },
    });
    select.dataset.remoteAjax = "on";
  }

  function hasBox(select) {
    var next = select.nextElementSibling;
    return !!next && next.classList.contains("select2-container");
  }

  // Makes a search-as-you-type box of every remote select that isn't one yet,
  // or that lost its box when another row of the same column was added (see
  // ajaxSelect2). Flask-AppBuilder makes a plain Select2 of a new row itself,
  // just before this sees it.
  function ready() {
    return !!window.jQuery.fn.select2 && document.readyState === "complete";
  }

  function boxes() {
    if (!ready()) return;
    form.querySelectorAll("select[data-remote-options]").forEach(function (select) {
      if (select.dataset.remoteAjax && hasBox(select)) return;
      ajaxSelect2(select);
    });
  }

  function remote(select) {
    if (select.dataset.remoteState) return;
    select.dataset.remoteState = "on";
    if (document.readyState === "complete") {
      // A filter the user just added. Every copy of the field carries the
      // values applied on this page as options, which only the rows
      // Flask-AppBuilder draws while the page loads should keep chosen.
      select.textContent = "";
      return;
    }
    showLabels(select, select.dataset.remoteOptions);
  }

  // Rows for filters already applied appear while the page is still loading,
  // before Select2 and the script that makes every .my_select2 one have run.
  window.addEventListener("load", boxes);

  function fillWithin(node) {
    if (node.nodeType !== 1) return;
    if (node.matches("select[data-lazy-options]")) fill(node);
    node.querySelectorAll("select[data-lazy-options]").forEach(fill);
    if (node.matches("select[data-remote-options]")) remote(node);
    node.querySelectorAll("select[data-remote-options]").forEach(remote);
  }

  new MutationObserver(function (changes) {
    changes.forEach(function (change) {
      change.addedNodes.forEach(fillWithin);
    });
    boxes();
  }).observe(form, { childList: true, subtree: true });
})();
