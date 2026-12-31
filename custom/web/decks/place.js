// The deck list is where it was (keepplace.py). In the head: is there a place to go back to? Then nothing is drawn before the page
// is there. kcPut, at the page's end: scrolls it there. As it goes, a page notes its place for the next one.
(function () {
  var p = window.kcPlace, root = document.documentElement, was = null, KEY = "kcList";
  var CLEAR = 8, TABS = 80;  // room over a row that is brought into view, and under it for the tab bar, which comes after this
  if (!p) { return; }
  function el() { return document.scrollingElement || root; }
  try { was = JSON.parse(sessionStorage.getItem(KEY)); } catch (e) {}
  if (!was || was.who !== p.who || p.top || !p.n) { was = null; }
  // (come back from a deck; the same visit's next page has seen to that)
  var fresh = p.back && !p.top && (!was || was.n !== p.n), touched = false;
  function shown() { root.classList.remove("kc-wait-place"); }
  if (was && was.y > 0 || fresh && !was) {
    root.classList.add("kc-wait-place");
    document.addEventListener("DOMContentLoaded", shown);  // (whatever happens: kcPut has been by then)
  }

  function there(row) { return row && row.getClientRects().length ? row : null; }
  function rows() { return document.querySelectorAll("tr.deck"); }
  // the row for the deck just left; hidden (Due Only: it is done), none
  function row() { return there(document.querySelector("tr.deck.current") || p.near && document.getElementById(p.near)); }

  // how far down the page a row is; as laid out, since the page is moved and shrunk while it comes and goes
  function down(e) {
    var y = 0;
    for (; e; e = e.offsetParent) { y += e.offsetTop; }
    return y;
  }

  // where the page is: how far down, and the rows in view with their places on the screen
  window.kcWhere = function () {
    var all = rows(), seen = [], y = el().scrollTop, start = all.length ? down(all[0].closest("table")) : 0;
    for (var i = 0; i < all.length; i++) {
      if (!all[i].offsetParent) { continue; }
      var top = start + all[i].offsetTop - y;
      if (top > innerHeight) { break; }
      if (top + all[i].offsetHeight > 0) { seen.push([all[i].id, Math.round(top)]); }
    }
    return {y: Math.max(0, Math.round(y)), rows: seen};
  };
  // the scroll position that has a place again: its deck's row where it was on the screen, else the first other row that was
  window.kcBackTo = function (at, first) {
    if (!at || at.y <= 0) { return 0; }
    var by = {}, y = null;
    at.rows.forEach(function (r) { by[r[0]] = r[1]; });
    function by_row(e) { return Math.max(0, down(e) - by[e.id]); }
    if (first && by[first.id] !== undefined) { y = by_row(first); }
    for (var i = 0; y === null && i < at.rows.length; i++) {
      var e = there(document.getElementById(at.rows[i][0]));
      if (e) { y = by_row(e); }
    }
    // (Due Only has hidden all of them: the first one after them comes in their place)
    for (e = at.rows.length ? document.getElementById(at.rows[0][0]) : null; y === null && e; e = e.nextElementSibling) {
      if (there(e)) { y = Math.max(0, down(e) - at.rows[0][1]); }
    }
    return y === null ? at.y : y;
  };
  // Rows are about to go or come on the page that is open, over those in view perhaps, and WebKit doesn't keep the place by
  // itself. What this gives is called after it and does: by the deck just left if that was in view (left), or by the first row
  // that is still there (but: not these, they were moved).
  window.kcHold = function () {
    var at = window.kcWhere();
    return function (left, but) {
      if (at.y <= 0) { return; }
      at.rows = at.rows.filter(function (r) { return !but || but.indexOf(r[0]) < 0; });
      var y = Math.round(window.kcBackTo(at, left && row()));
      if (Math.abs(el().scrollTop - y) > 1) { scrollTo(0, y); window.kcAt = el().scrollTop; }
    };
  };
  // (what comes under the rows a moment later may be what made the page long enough: until then it has the room for it)
  function room(y) {
    var short = y + innerHeight - el().scrollHeight, e;
    if (short <= 0) { return; }
    e = document.createElement("div");
    e.id = "kc-room"; e.style.height = Math.ceil(short) + "px";
    document.body.appendChild(e);
    setTimeout(window.kcRoom, 4000);
  }
  window.kcRoom = function () { var e = document.getElementById("kc-room"); if (e) { e.remove(); } };

  window.kcPut = function () {
    window.kcPut = null;
    if (!was && !fresh) { return; }
    var e = row(), y = window.kcBackTo(was, e);
    if (fresh && e) {
      var high = e.offsetHeight, foot = innerHeight - TABS, half = down(e) + high / 2;
      var most = down(e) - CLEAR, least = down(e) + high - foot;  // (between these scroll positions all of it is in view)
      if (!was || !was.rows.some(function (r) { return r[0] === e.id; })) {
        if (y > most || y < least) { y = Math.round(half - foot / 2); }  // it wasn't in view, nor is it now: to the middle
      } else if (y > half) { y = most; } else if (y < half - foot) { y = least; }  // it was, but only an edge of it
      y = Math.max(0, y);
    }
    if (y > 0) {
      if (p.late) { room(y); }
      scrollTo(0, y);
      y = window.kcAt = el().scrollTop;
      var list = document.querySelector("body > center");  // (the page settles back around the middle of the screen: page_enter.css)
      if (list) { list.style.transformOrigin = "50% " + Math.round(y + innerHeight * .38 - down(list)) + "px"; }
      // (iOS puts a new page at its top as the first of it arrives: seen to once more, unless a finger is on it by then)
      requestAnimationFrame(function () { requestAnimationFrame(function () {
        if (!touched && Math.abs(el().scrollTop - window.kcAt) > 2) { scrollTo(0, window.kcAt); }
      }); });
      if (fresh && e && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
        e.classList.add("kc-lit");
        setTimeout(function () { e.classList.add("kc-unlit"); }, 380);
        setTimeout(function () { e.classList.remove("kc-lit", "kc-unlit"); }, 1300);
      }
    }
    shown();
  };

  addEventListener("touchstart", function () { touched = true; }, {passive: true});
  function note() {
    try {
      var at = window.kcKept || window.kcWhere();  // (kcKept: while a deck is searched for, deckfind.js)
      sessionStorage.setItem(KEY, JSON.stringify({who: p.who, n: p.n, y: at.y, rows: at.rows}));
    } catch (e) {}
  }
  addEventListener("pagehide", note);
  document.addEventListener("visibilitychange", function () { if (document.visibilityState === "hidden") { note(); } });
})();
