// The page on the screen made into another one of the same kind, part by part (inplace.py; pageparts.py says what p holds).
// kcMark, kcSift, kcTidy, kcToday and kcShut are what decklist.js, dueonly.js, deckpage.js, today.js and deckmenu.js do to a page's
// rows as it opens; kcRoom takes away the room place.js left for what comes under them.
(function (p) {
  function no(why) { pycmd("kcplace:" + why + ":" + p.page); }
  if (p.page && window.kcPage !== p.page) { return no("late"); }  // (another page, still or already)
  // Anki dims a page that has to be drawn again (fade_out_webview), and its own style takes half a second either way: bright
  // at once, as a loaded page is
  var b = document.body;
  if (b.style.opacity) {
    b.style.transition = "none"; b.style.removeProperty("opacity"); b.offsetWidth; b.style.removeProperty("transition");
  }
  if (window.kcBack) { window.kcBack(); }
  if (p.n === undefined) { return; }  // (nothing differs)

  function made(html) { var t = document.createElement("template"); t.innerHTML = html; return t.content; }
  function plain(html) { return html.indexOf("&") < 0 ? html : made(html).textContent; }
  var table = document.querySelector(p.list ? "table.kc-decks" : "center > table"), late = [];
  if (!table) { return no("table"); }

  function rows() {  // the deck list's; false: they aren't the ones that were sent
    var there = Array.prototype.slice.call(table.querySelectorAll("tr.deck")), i;
    if (there.length !== p.n) { return false; }
    // (place.js: Due Only may hide some of them, or show others, over those in view)
    var back = window.kcHold && document.documentElement.classList.contains("kc-due-only") && window.kcHold(), moved = [];
    (p.swap || []).forEach(function (s) {
      var row = made(s[1]).firstElementChild;
      there[s[0]].replaceWith(row);
      there[s[0]] = row;
    });
    (p.counts || []).forEach(function (c) {  // (as Anki writes RWKV's: decklist.js says what is kept)
      var e = document.getElementById(c[0]);
      if (!e) { return; }
      e.textContent = plain(c[3]);
      e.className = c[1];
      e.title = plain(c[2]);
    });
    if (p.cut) {
      var next = there[p.cut[0] + p.cut[1]] || there[there.length - 1].nextSibling, body = there[0].parentNode;
      for (i = 0; i < p.cut[1]; i++) { moved.push(there[p.cut[0] + i].id); there[p.cut[0] + i].remove(); }
      body.insertBefore(made(p.cut[2]), next);
    }
    if (p.current !== undefined) {
      table.querySelectorAll("tr.deck").forEach(function (r) { r.classList.toggle("current", r.id === p.current); });
    }
    if (p.swap || p.cut) {
      if (window.kcShut) { window.kcShut(); }  // (a row slid aside: its buttons lie over the list)
      if (window.kcMark) { window.kcMark(); }
      if (window.jQuery && window.jQuery.ui && window.init) { window.init(); }  // (a tablet's: decks dragged with a pointer)
    }
    if (window.kcSift) { window.kcSift(); }
    if (window.kcToday) { window.kcToday(); }
    if (back) { back(false, moved); }
    return true;
  }

  function counts() {  // a deck's page
    var body = table.querySelector("table").tBodies[0], due = body.querySelector(".review-count");
    due = due ? due.textContent : "";
    body.innerHTML = p.rows;
    var next = body.querySelector(".review-count");
    // RWKV is working it out: the last number stays until the new one comes
    if (next && next.textContent === "\u2026" && /\d/.test(due)) { next.textContent = due; }
    if (window.kcTidy) { window.kcTidy(); }
  }

  function capsules() {
    var card = document.querySelector(".kc-actions");
    if (!card) { return false; }
    card.innerHTML = p.acts;
    late.push(card);
    return true;
  }

  function under() {  // what add-ons put under the rows
    var u = p.under, live = [], part = table.parentNode, scripts = [], heat = false, i;
    for (var e = p.list ? table.nextElementSibling : table; e && (e = e.nextElementSibling);) { live.push(e); }
    if (live.length !== u.n) { return false; }
    function put(html, where) {
      var f = made(html);
      heat = heat || !!f.querySelector(".rh-container #cal-heatmap");  // (it can be there without its calendar)
      scripts.push.apply(scripts, f.querySelectorAll("script"));
      late.push.apply(late, f.children);
      part.insertBefore(f, where);
    }
    var files = {};
    document.querySelectorAll("script[src]").forEach(function (s) { files[s.src] = 1; });
    (u.set || []).forEach(function (s) { put(s[1], live[s[0]]); live[s[0]].remove(); });
    if (u.cut) {
      put(u.cut[2], live[u.cut[0] + u.cut[1]] || null);
      for (i = 0; i < u.cut[1]; i++) { live[u.cut[0] + i].remove(); }
    }
    // a script that is put in doesn't run: one made here does, each after the one before it, and after those of the change
    // before this one, whose files may still be on their way (the heatmap: Undo right after a return)
    window.kcScripts = (window.kcScripts || Promise.resolve()).then(function () { return new Promise(function (done) {
      (function run() {
        var s = scripts.shift();
        if (s && !s.isConnected) { return run(); }  // (the change after this one has taken it out)
        if (!s) {
          done();
          if (heat) {
            setTimeout(function () { if (!part.querySelector(".rh-container svg")) { no("heatmap"); } }, 400);
          }
          return;
        }
        if (s.src && files[s.src]) { return run(); }
        var n = document.createElement("script");
        for (var a = 0; a < s.attributes.length; a++) { n.setAttribute(s.attributes[a].name, s.attributes[a].value); }
        if (s.src) { n.onload = n.onerror = run; }
        n.textContent = s.textContent;
        s.replaceWith(n);
        if (!s.src) { run(); }
      })();
    }); });
    return true;
  }

  if (p.list) {
    if (!rows()) { return no("rows"); }
  } else if (p.rows !== undefined) { counts(); }
  if (p.acts !== undefined && !capsules()) { return no("capsules"); }
  if (p.under && !under()) { return no("under"); }
  if (window.kcRoom) { (window.kcScripts || Promise.resolve()).then(function () { setTimeout(window.kcRoom, 400); }); }
  if (p.late && document.body.animate && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
    late.forEach(function (x) { x.animate([{opacity: 0}, {opacity: 1}], {duration: 160, easing: "ease-out"}); });
  }
})(__CHANGE__);
