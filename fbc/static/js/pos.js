// The Point of Sale page (#279): a cart, a way to add Units (search, Unit
// number or the camera) and Save. The cart and the sale's ID are kept in the
// phone's storage, so a reload or a lost signal doesn't lose them and a
// retried Save is the same sale. Everything else is rendered by the server.
(function () {
  var root = document.getElementById("pos");
  if (!root) return;
  var urls = JSON.parse(root.getAttribute("data-urls"));
  var csrf = root.getAttribute("data-csrf");
  var KEY = "fbc-pos-cart";
  var cart = { saleId: null, items: [], rate: root.getAttribute("data-tax-rate") };
  var $ = function (id) { return document.getElementById(id); };

  function load() {
    try {
      var saved = JSON.parse(localStorage.getItem(KEY));
      if (saved && saved.items) cart = saved;
    } catch (e) {}
  }
  function store() {
    try { localStorage.setItem(KEY, JSON.stringify(cart)); } catch (e) {}
  }
  function uuid() {
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
      var r = (Math.random() * 16) | 0;
      return (c === "x" ? r : (r & 3) | 8).toString(16);
    });
  }
  function money(n) { return "$" + Number(n || 0).toFixed(2); }
  function say(text, kind) {
    var box = $("pos-message");
    box.className = "alert alert-" + (kind || "danger");
    box.textContent = text;
    box.style.display = text ? "" : "none";
  }
  function send(url, body) {
    var headers = { "Content-Type": "application/json" };
    if (csrf) headers["X-CSRFToken"] = csrf;
    return fetch(url, { method: "POST", headers: headers, credentials: "same-origin", body: JSON.stringify(body) })
      .then(function (r) { return r.json().then(function (d) { d.ok = r.ok; return d; }); });
  }
  function get(url) {
    return fetch(url, { credentials: "same-origin" })
      .then(function (r) { return r.json().then(function (d) { d.ok = r.ok; return d; }); });
  }
  function text(parent, tag, value, cls) {
    var el = document.createElement(tag);
    el.textContent = value;
    if (cls) el.className = cls;
    parent.appendChild(el);
    return el;
  }
  function describe(u) {
    return [u.pressing, u.grades, u.box, u.price == null ? "" : money(u.price)]
      .filter(Boolean).join(" · ");
  }

  function subtotal() {
    return cart.items.reduce(function (s, i) { return s + (Number(i.price) || 0); }, 0);
  }
  function tax() { return Math.round(subtotal() * (Number(cart.rate) || 0)) / 100; }

  function render() {
    var list = $("pos-cart");
    list.textContent = "";
    cart.items.forEach(function (item) {
      var row = document.createElement("div");
      row.className = "panel panel-default";
      var body = text(row, "div", "", "panel-body");
      text(body, "b", item.artist + " – " + item.title);
      text(body, "div", "#" + item.id + " · " + describe(item), "text-muted");
      var group = text(body, "div", "", "input-group input-group-lg");
      group.style.marginTop = "6px";
      text(group, "span", "$", "input-group-addon");
      var price = document.createElement("input");
      price.type = "number"; price.step = "0.01"; price.min = "0";
      price.inputMode = "decimal"; price.className = "form-control";
      price.value = item.price == null ? "" : item.price;
      price.addEventListener("change", function () {
        item.price = price.value === "" ? 0 : Number(price.value);
        $("pos-total").value = "";
        changed();
      });
      group.appendChild(price);
      var remove = document.createElement("span");
      remove.className = "input-group-btn";
      var rb = text(remove, "button", "Remove", "btn btn-default");
      rb.type = "button";
      rb.addEventListener("click", function () {
        cart.items = cart.items.filter(function (i) { return i !== item; });
        $("pos-total").value = "";
        changed();
      });
      group.appendChild(remove);
      list.appendChild(row);
    });
    $("pos-empty").style.display = cart.items.length ? "none" : "";
    $("pos-totals").style.display = cart.items.length ? "" : "none";
    $("pos-rate").value = cart.rate == null ? "" : cart.rate;
    sum();
  }
  function sum() {
    $("pos-sum").textContent = "Items " + money(subtotal()) + " + tax " + money(tax()) +
      " = buyer pays " + money(subtotal() + tax());
  }
  function changed() { store(); render(); }

  function add(u) {
    if (cart.items.some(function (i) { return i.id === u.id; })) {
      say("Unit " + u.id + " is already in the cart.", "info");
      return;
    }
    if (!cart.saleId) cart.saleId = uuid();
    u.price = u.price == null ? 0 : u.price;
    cart.items.push(u);
    $("pos-total").value = "";
    say("");
    changed();
  }
  function addById(id) {
    return get(urls.unit.replace(/0$/, String(id))).then(function (d) {
      if (d.ok) add(d.unit); else say(d.error);
    });
  }

  // The phone's keyboard covers the lower half of the screen, and the results
  // are below the search box. So the box is scrolled to the top when it's
  // used, and the results list is only as tall as the room above the
  // keyboard, and scrolls inside itself. Enter closes the keyboard.
  var addBox = document.querySelector(".pos-add");
  function fit() {
    var results = $("pos-results");
    var view = window.visualViewport ? window.visualViewport.height : window.innerHeight;
    var room = view - results.getBoundingClientRect().top - 12;
    results.style.maxHeight = Math.max(room, 120) + "px";
    results.style.overflowY = "auto";
  }
  function lift() {
    addBox.scrollIntoView({ block: "start" });
    fit();
  }
  // The box is only scrolled to the top when the keyboard opens (the screen
  // gets much shorter), never while a finger is down. Starting a scroll in
  // the box, or the address bar sliding away as the page scrolls, also fire
  // these events, and lifting then made the page jump.
  var touching = false, lastView = window.visualViewport ? window.visualViewport.height : window.innerHeight;
  document.addEventListener("touchstart", function () { touching = true; }, { passive: true });
  ["touchend", "touchcancel"].forEach(function (name) {
    document.addEventListener(name, function () { touching = false; }, { passive: true });
  });
  if (window.visualViewport) {
    window.visualViewport.addEventListener("resize", function () {
      var view = window.visualViewport.height, opened = lastView - view > 150;
      lastView = view;
      if (opened && !touching) lift(); else fit();
    });
  }
  $("pos-q").addEventListener("focus", function () { if (!touching) setTimeout(lift, 300); });
  $("pos-q").addEventListener("keydown", function (e) {
    if (e.key === "Enter") { e.preventDefault(); $("pos-q").blur(); }
  });

  // Search as you type.
  var timer = null, seq = 0;
  function search() {
    var q = $("pos-q").value.trim(), box = $("pos-box").value;
    var results = $("pos-results");
    if (!q && !box) { results.textContent = ""; return; }
    var mine = ++seq;
    get(urls.search + "?q=" + encodeURIComponent(q) + "&box=" + encodeURIComponent(box)).then(function (d) {
      if (mine !== seq) return;
      results.textContent = "";
      if (!d.units.length) { text(results, "div", "No unsold Units match.", "list-group-item text-muted"); return; }
      d.units.forEach(function (u) {
        var a = document.createElement("a");
        a.href = "#"; a.className = "list-group-item";
        text(a, "b", u.artist + " – " + u.title);
        text(a, "div", "#" + u.id + " · " + describe(u), "text-muted");
        a.addEventListener("click", function (e) { e.preventDefault(); add(u); });
        results.appendChild(a);
      });
      fit();
    });
  }
  $("pos-q").addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(search, 200); });
  $("pos-box").addEventListener("change", search);
  $("pos-add-id").addEventListener("click", function () {
    var id = $("pos-id").value;
    if (id) addById(id).then(function () { $("pos-id").value = ""; });
  });

  // Prices.
  $("pos-total").addEventListener("change", function () {
    var total = $("pos-total").value;
    if (total === "") return;
    send(urls.spread, { ids: cart.items.map(function (i) { return i.id; }), total: total }).then(function (d) {
      if (!d.ok) { say(d.error); return; }
      cart.items.forEach(function (i) { i.price = d.prices[String(i.id)]; });
      store(); render();
    });
  });
  $("pos-rate").addEventListener("input", function () { cart.rate = $("pos-rate").value; store(); sum(); });

  // Save. The same sale ID goes with every try.
  var saving = false;
  $("pos-save").addEventListener("click", function () {
    if (saving) return;
    saving = true;
    $("pos-save").disabled = true;
    var prices = {};
    cart.items.forEach(function (i) { prices[i.id] = i.price; });
    send(urls.sale, {
      sale_id: cart.saleId, prices: prices, tax_rate: cart.rate,
      payment_method_id: $("pos-method").value, reference: $("pos-ref").value,
      fee: $("pos-fee").value
    }).then(function (d) {
      if (!d.ok) { say(d.error); return; }
      cart = { saleId: null, items: [], rate: root.getAttribute("data-tax-rate") };
      store(); render();
      $("pos-ref").value = ""; $("pos-fee").value = ""; $("pos-total").value = "";
      say("Saved. Sold " + money(d.sold_price) + ", plus tax " + money(d.sales_tax) + ".", "success");
    }).catch(function () {
      say("Couldn't reach the server. Press Save again when there's signal: it won't be saved twice.");
    }).then(function () { saving = false; $("pos-save").disabled = false; });
  });
  $("pos-clear").addEventListener("click", function () {
    cart = { saleId: null, items: [], rate: cart.rate };
    store(); render();
  });

  // The camera. Chrome has a QR reader of its own (BarcodeDetector); Firefox
  // and Safari don't, so there jsQR (static/js/jsQR.js) reads frames drawn
  // onto a canvas. A tag's link is /u/<id>; the phone's camera app opens that
  // link on its own too.
  var SCAN_WIDTH = 800;
  $("pos-scan").addEventListener("click", function () {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      say("The camera needs the site opened over https. Scan the tag with the phone's camera app instead.", "info");
      return;
    }
    var native = "BarcodeDetector" in window;
    if (!native && typeof jsQR !== "function") {
      say("This browser can't read QR codes here. Scan the tag with the phone's camera app instead.", "info");
      return;
    }
    var video = $("pos-video"), stream, running = true;
    var detector = native ? new BarcodeDetector({ formats: ["qr_code"] }) : null;
    var canvas = document.createElement("canvas");
    var ctx = canvas.getContext("2d", { willReadFrequently: true });
    function read() {
      if (detector) {
        return detector.detect(video).then(function (codes) { return codes.length ? codes[0].rawValue : ""; });
      }
      var w = video.videoWidth, h = video.videoHeight;
      if (!w || !h) return Promise.resolve("");
      var scale = Math.min(1, SCAN_WIDTH / w);
      canvas.width = Math.round(w * scale);
      canvas.height = Math.round(h * scale);
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      var image = ctx.getImageData(0, 0, canvas.width, canvas.height);
      var code = jsQR(image.data, image.width, image.height, { inversionAttempts: "dontInvert" });
      return Promise.resolve(code ? code.data : "");
    }
    function stop() {
      running = false;
      if (stream) stream.getTracks().forEach(function (t) { t.stop(); });
      video.style.display = "none";
    }
    navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } }).then(function (s) {
      stream = s; video.srcObject = s; video.style.display = ""; video.play();
      (function tick() {
        if (!running) return;
        read().then(function (text) {
          var m = /\/u\/(\d+)\s*$/.exec(text);
          if (m) { stop(); addById(m[1]); } else setTimeout(tick, 250);
        }).catch(function () { setTimeout(tick, 250); });
      })();
      video.onclick = stop;
    }).catch(function () { say("The camera isn't available."); });
  });

  load();
  render();
  var wanted = /[?&]add=(\d+)/.exec(location.search);
  if (wanted) {
    addById(wanted[1]);
    history.replaceState(null, "", location.pathname);
  }
})();
