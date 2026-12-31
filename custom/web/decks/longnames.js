// A deck's name that is too long for one line has two, "…" only where those don't hold it either (pagelook.py). The rows stay as
// high as they are: where two lines are higher than that (a large Text Size for Decks), or a word is wider than the line, the name
// has its one line with "…". Names that fit are left alone. What is laid out again before a frame is only those on the screen and
// near it; the others, with some hundred decks, a moment later: no row moves for it. The names of decks found (deckfind.js) that
// have no line for their parents are treated alike.
(function () {
  var NAMES = "table.kc-decks a.deck, #kc-found b:only-child", later = null;
  var FREE = 2, OVER = 3;  // (px over and under two lines, together; for accents, in the style)
  function box(e) { return e.getBoundingClientRect(); }
  function one(e) { e.classList.remove("kc-two"); e.style.maxWidth = ""; }
  function fit(all) {
    var turn = [], pad = null, rest = false, table = document.querySelector("table.kc-decks"), by;
    clearTimeout(later);
    if (!table) { return; }
    by = table.offsetWidth ? box(table).width / table.offsetWidth : 1;
    if (Math.abs(by - 1) < .003) { by = 1; }  // (else the page comes in, a little smaller or larger than it will be: page_enter.css)
    document.querySelectorAll(NAMES).forEach(function (e) {  // (all is read first, then written)
      var at = box(e), two = e.classList.contains("kc-two"), room, off = 0, cell, wants;
      if (!at.width) { return; }  // (its row is hidden)
      if (!all && (at.bottom < -innerHeight || at.top > 2 * innerHeight)) { rest = true; return; }
      if (e.tagName === "A") {
        cell = box(e.parentNode);
        if (!pad) { pad = getComputedStyle(e.parentNode); pad = [parseFloat(pad.paddingLeft), parseFloat(pad.paddingRight)]; }
        off = Math.ceil((at.left - cell.left) / by - pad[0] + (by === 1 ? 0 : .1));  // the indent, the arrow and the tile
        room = cell.width / by - pad[0] - pad[1] - off;
        if (!two) { e.kcWide = at.width / by; }
      } else {
        room = e.clientWidth;
        if (!two) { e.kcWide = e.scrollWidth; }
      }
      wants = e.kcWide > room + .5 && !(e.kcNot >= room);  // (kcNot: two lines didn't do in this much room)
      if (wants !== two || two && room < e.kcRoom - .5) {  // (kcRoom: they did in this much, not surely in less)
        turn.push({e: e, two: wants, off: off, room: room, row: e.closest("tr.deck, .kc-hit")});
      }
    });
    turn.forEach(function (t) { t.high = t.row.offsetHeight; });
    turn = turn.filter(function (t) { if (!t.two) { one(t.e); } return t.two; });
    turn.forEach(function (t) {
      t.e.classList.add("kc-two");
      t.e.kcRoom = t.room;
      if (t.off) { t.e.style.maxWidth = "calc(100% - " + t.off + "px)"; }
    });
    turn.filter(function (t) {
      return t.e.scrollWidth > t.e.clientWidth || t.e.offsetHeight - OVER > t.high - FREE || t.row.offsetHeight > t.high;
    }).forEach(function (t) { one(t.e); t.e.kcNot = t.room; });
    if (rest) { later = setTimeout(function () { fit(true); }, 400); }
  }
  // at the page's end, and by inplace.js for rows that are put in later; anew: with another size of text (pagetext.js)
  window.kcNames = function (anew) {
    if (anew) { document.querySelectorAll(NAMES).forEach(function (e) { one(e); e.kcWide = e.kcNot = 0; }); }
    fit();
  };
  function start() {
    if (!window.ResizeObserver) { return; }
    // (told before the frame that shows it: rows folded or shown again, a count that needs more room, the phone turned)
    var watch = new ResizeObserver(function () { fit(); });
    ["table.kc-decks", "table.kc-decks th", "#kc-found"].forEach(function (s) {
      var e = document.querySelector(s);
      if (e) { watch.observe(e); }
    });
  }
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", start); } else { start(); }
})();
