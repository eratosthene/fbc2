// Signing out (#304). A phone can be lost, so signing out clears what the app
// saved on it: the Point of Sale's cart now, saved Units and queued sales when
// they exist (#284). What counts as saved data is named by prefix:
//   localStorage keys   fbc-pos-*  and  fbc-data-*
//   IndexedDB databases fbc-data-*
// Preferences, such as the Columns choice, stay. A feature that saves data
// uses those names, and one that holds work not yet sent (queued sales)
// registers a check here, so signing out can't lose it.
//
//   fbcPhoneData.waiting(function () { return number of unsent items; });
(function () {
  var checks = [];
  var KEY = /^(fbc-pos-|fbc-data-)/;
  var DATABASE = /^fbc-data-/;

  window.fbcPhoneData = {
    waiting: function (check) { checks.push(check); },
  };

  function unsent() {
    return checks.reduce(function (total, check) {
      try { return total + (Number(check()) || 0); } catch (e) { return total; }
    }, 0);
  }

  function clear() {
    try {
      Object.keys(localStorage).filter(function (k) { return KEY.test(k); })
        .forEach(function (k) { localStorage.removeItem(k); });
    } catch (e) {}
    try {
      if (window.indexedDB && indexedDB.databases) {
        return indexedDB.databases().then(function (dbs) {
          dbs.filter(function (d) { return DATABASE.test(d.name); })
            .forEach(function (d) { indexedDB.deleteDatabase(d.name); });
        }).catch(function () {});
      }
    } catch (e) {}
    return Promise.resolve();
  }

  document.addEventListener("click", function (event) {
    var link = event.target.closest && event.target.closest("a[href]");
    if (!link || !/\/logout\/?$/.test(new URL(link.href, location.href).pathname)) return;
    event.preventDefault();
    var n = unsent();
    if (n > 0) {
      alert(n + (n === 1 ? " item is" : " items are") + " still waiting to send. Sign out after " +
        (n === 1 ? "it has" : "they have") + " been sent, or the data would be lost.");
      return;
    }
    clear().then(function () { location.href = link.href; });
  });
})();
