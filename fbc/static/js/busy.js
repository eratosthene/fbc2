// Feedback for a tap (#314): a thin bar across the top and a dimmed page while
// the next page loads, and a second press of the same form is ignored, so a
// slow Ship This can't be sent twice. It does nothing for a link that opens
// elsewhere or downloads (add data-no-busy to one that does, and the safety
// timer below ends the wait if one slips through).
(function () {
  var SAFETY_MS = 15000;
  var root = document.documentElement;
  var timer = null;

  // iPhone Safari only draws :active (the press effect in fbc.css) when the
  // page has a touch listener.
  document.addEventListener("touchstart", function () {}, { passive: true });

  function start() {
    root.classList.add("fbc-busy");
    clearTimeout(timer);
    timer = setTimeout(stop, SAFETY_MS);
  }
  function stop() {
    root.classList.remove("fbc-busy");
    clearTimeout(timer);
    Array.prototype.forEach.call(document.querySelectorAll("form[data-fbc-sent]"), function (f) {
      f.removeAttribute("data-fbc-sent");
    });
  }
  // The Back button can show this page again from memory, still marked busy.
  window.addEventListener("pageshow", stop);

  function leavesThisPage(a) {
    if (a.hasAttribute("download") || a.hasAttribute("data-no-busy")) return false;
    if (a.target && a.target !== "_self") return false;
    if (a.protocol !== "http:" && a.protocol !== "https:") return false;
    if (a.origin !== window.location.origin) return false;
    // A link to a place on this same page only scrolls. A bare "#" (Add Filter
    // in a search, and other links a script handles) has an empty hash, so it
    // is read from the attribute: it used to dim the page for the full safety
    // wait.
    var href = a.getAttribute("href") || "";
    if (href.charAt(0) === "#") return false;
    if (a.hash && a.pathname === window.location.pathname && a.search === window.location.search) return false;
    return true;
  }

  document.addEventListener("click", function (e) {
    if (e.defaultPrevented || e.button !== 0) return;
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target.closest && e.target.closest("a[href]");
    if (a && leavesThisPage(a)) start();
  });

  document.addEventListener("submit", function (e) {
    // A confirm() that was cancelled, or a form a script sends itself.
    if (e.defaultPrevented) return;
    var form = e.target;
    var to = (e.submitter && e.submitter.formTarget) || form.target;
    if (form.hasAttribute("data-no-busy") || (to && to !== "_self")) return;
    if (form.hasAttribute("data-fbc-sent")) {
      e.preventDefault();
      return;
    }
    // Not disabling the button: a disabled one leaves its name and value out
    // of the form, and Ship This's buttons are told apart by them.
    form.setAttribute("data-fbc-sent", "1");
    start();
  });
})();
