// Search Decks (deckfind.py): the field over the deck list, and what it finds in the list's place, decks in folded ones too. Python
// is asked for the names and counts when the field is first tapped, and again when the list's counts change.
(function () {
  var root = document.documentElement, MOST = 40, line, field, out, all = null, on = false;
  var finger = false, lifted = 0, quiet = false, down = null, ending = null, telling = null;
  function el() { return document.scrollingElement || root; }
  function plain(s) { return s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); }
  function words(n, one, many) { return n + " " + (n === 1 ? one : many); }
  function box(tag, cls, text) {
    var e = document.createElement(tag);
    e.className = cls;
    if (text !== undefined) { e.textContent = text; }
    return e;
  }

  // --- what is found
  function ask() {
    pycmd("kcfind:decks", function (got) {
      if (!got) { return; }
      all = got.map(function (d) {
        return {id: d[0], name: d[1], up: d[2], counts: d.slice(3), key: plain(d[1]), text: plain(d[1] + " " + d[2])};
      });
      if (on) { run(); }
    });
  }
  function count(d, k) {  // (a row that is there says it: RWKV's last number stays there until the new one is in)
    var kind = ["new", "learn", "review"][k], e = document.getElementById("deck-" + d.id + "-" + kind + "-count");
    var t = e ? e.textContent : String(d.counts[k]);
    return box("span", t === "0" ? "zero-count" : kind + "-count", t);
  }
  function row(d) {
    var a = box("a", "kc-hit"), name = box("span", "kc-hit-name"), c = [0, 1, 2].map(function (k) { return count(d, k); });
    a.href = "#"; a.id = "kc-hit-" + d.id; a.setAttribute("role", "button");
    name.append(box("b", "", d.name));
    if (d.up) { name.append(box("small", "", d.up)); }
    a.append(name, c[0], c[1], c[2]);
    a.setAttribute("aria-label", d.name + (d.up ? ", in " + d.up.replace(/ › /g, ", ") : "") + ", " + c[0].textContent + " new, " +
      c[1].textContent + " learning, " + c[2].textContent.replace("\u2026", "counting") + " due");
    return a;
  }
  function tell(text) {  // VoiceOver: how many there are, once the typing has paused
    clearTimeout(telling);
    telling = setTimeout(function () { document.getElementById("kc-said").textContent = text; }, 700);
  }
  function run() {
    var parts = plain(field.value).split(/\s+/).filter(Boolean), q = parts.join(" ");
    line.classList.toggle("kc-full", !!field.value);
    if (q && !all) { return; }  // (its answer comes back here)
    root.classList.toggle("kc-hits", !!q);
    out.textContent = "";
    if (!q) { return; }
    var tiers = [[], [], []], got, card;
    all.forEach(function (d) {  // the name itself, names that start so, the others: each in the list's order
      if (parts.every(function (w) { return d.text.indexOf(w) >= 0; })) { tiers[d.key === q ? 0 : d.key.indexOf(q) === 0 ? 1 : 2].push(d); }
    });
    got = tiers[0].concat(tiers[1], tiers[2]);
    tell(got.length ? words(got.length, "deck", "decks") : "No results");
    if (!got.length) { out.append(box("p", "", "No Results")); return; }
    card = box("div", "kc-hits-card");
    got.slice(0, MOST).forEach(function (d) { card.append(row(d)); });
    out.append(card);
    if (got.length > MOST) { out.append(box("p", "", words(got.length - MOST, "more deck", "more decks"))); }
  }
  // (Python, when the list has been counted or drawn again)
  window.kcFound = function () { if (on) { ask(); } };

  // --- the search begins and ends
  function slide(by) {  // the list goes up to the title's place, and back
    var list = line.parentNode;
    if (!by || !list.animate || matchMedia("(prefers-reduced-motion: reduce)").matches) { return; }
    list.animate([{transform: "translateY(" + by + "px)"}, {transform: "none"}], {duration: 240, easing: "cubic-bezier(.32,.72,0,1)"});
  }
  function top() { return line.getBoundingClientRect().top; }
  function list() { return document.querySelector("table.kc-decks").getBoundingClientRect().top; }
  function fixed() {  // iOS zooms a page in on a field whose text is under 16 points, unless the page doesn't allow it (as editorfixed.js)
    var m = document.querySelector('meta[name="viewport"]'), z = window.__kiokuZoom || 1;
    if (!m || m.kcFixed) { return; }
    m.kcFixed = true;
    m.setAttribute("data-kioku-viewport", "width=device-width, initial-scale=1, minimum-scale=1, maximum-scale=1, user-scalable=no");
    m.content = (z === 1 ? "width=device-width, " : "") + "initial-scale=" + z + ", minimum-scale=" + z + ", maximum-scale=" + z +
      ", user-scalable=no";
  }
  function begin() {
    clearTimeout(ending);
    if (on) { return; }
    on = true;
    window.kcKept = window.kcWhere && window.kcWhere();  // (place.js: the list goes back there, also from a deck that was found)
    var was = top();
    root.classList.add("kc-finding");
    scrollTo(0, 0);
    slide(was - top());
    ask();
  }
  function end(stay) {  // stay: the list was moved meanwhile, with nothing typed
    clearTimeout(ending);
    if (!on) { return; }
    on = false;
    var was = top(), moved = stay && el().scrollTop > 0, at = list();
    field.value = "";
    run();
    quiet = true; field.blur(); quiet = false;
    root.classList.remove("kc-finding");
    if (moved) { scrollTo(0, el().scrollTop + list() - at); } else {
      scrollTo(0, window.kcBackTo ? window.kcBackTo(window.kcKept) : 0);
      slide(was - top());
    }
    window.kcKept = null;
    pycmd("kcfind:end");
  }
  // with nothing typed the list itself is there: once a finger has moved it, or was put beside the field, the search is over
  // (later: the tap may be on a deck, which must not move away under it)
  function idle() {
    clearTimeout(ending);
    if (on && !field.value && document.activeElement !== field) { ending = setTimeout(function () { if (!finger) { end(true); } }, 350); }
  }
  function lower() { quiet = true; field.blur(); quiet = false; idle(); }

  function start() {
    line = document.getElementById("kc-find");
    if (!line) { return; }
    field = line.querySelector("input"); out = document.getElementById("kc-found");
    line.addEventListener("touchstart", fixed, {passive: true});
    field.addEventListener("focus", function () { fixed(); begin(); });
    field.addEventListener("input", run);
    field.addEventListener("keydown", function (e) {
      e.stopPropagation();
      if (e.key === "Enter" && !e.isComposing) { lower(); } else if (e.key === "Escape") { end(); }
    });
    field.addEventListener("blur", function () {
      if (quiet) { return; }
      setTimeout(function () {
        if (!on || document.activeElement === field || !document.hasFocus() || document.visibilityState !== "visible") { return; }
        // a finger on the page: the keyboard goes, what was found stays. Else it was the keyboard's own Done
        if (finger || Date.now() - lifted < 600) { idle(); } else { end(); }
      }, 0);
    });
    line.querySelectorAll("button").forEach(function (b) {  // (none of them takes the keyboard away by itself)
      b.addEventListener("mousedown", function (e) { if (on) { e.preventDefault(); } });
    });
    document.getElementById("kc-clear").addEventListener("click", function () { field.value = ""; run(); field.focus(); });
    document.getElementById("kc-cancel").addEventListener("click", function () { end(); });
    out.addEventListener("click", function (e) {
      var a = e.target.closest("a.kc-hit");
      if (a) { e.preventDefault(); pycmd("open:" + a.id.slice(7)); }  // (as Anki's own row)
    });
    document.addEventListener("touchstart", function (e) {
      finger = true;
      down = on && e.touches.length === 1 ? {y: e.touches[0].clientY, x: e.touches[0].clientX, top: el().scrollTop <= 0, by: 0} : null;
    }, {passive: true});
    document.addEventListener("touchmove", function (e) {
      if (!down) { return; }
      var dy = e.touches[0].clientY - down.y;
      down.by = Math.abs(dy) > 1.5 * Math.abs(e.touches[0].clientX - down.x) ? dy : 0;
      if (Math.abs(dy) > 10 && document.activeElement === field) { lower(); }
    }, {passive: true});
    document.addEventListener("touchend", function () {
      finger = false; lifted = Date.now();
      if (down && down.top && down.by > 70) { end(); } else { idle(); }  // (pulled down from its start)
      down = null;
    }, {passive: true});
    document.addEventListener("touchcancel", function () { finger = false; lifted = Date.now(); down = null; idle(); }, {passive: true});
    document.addEventListener("scroll", function () { if (ending) { idle(); } }, {passive: true});
  }
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", start); } else { start(); }
})();
