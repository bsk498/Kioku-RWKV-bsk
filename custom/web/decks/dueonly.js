// Due Only (deckfind.py): the deck list without the decks that have nothing to do today. A deck that something in it is due in
// stays; "…" counts as due. The rows are only hidden: Today, a carried deck and the folds go by all of them.
(function () {
  var root = document.documentElement, sifted = false, watched = null, late = null;
  function level(row) {  // (Anki indents a subdeck with no-break spaces, before the arrow's place)
    var n = row.cells[0].firstChild;
    return n && n.nodeType === 3 ? n.data.length : 0;
  }
  function due(row) {  // (kcStay: the decks that stay with three zeros, from Python)
    return (window.kcStay || []).indexOf(row.id) >= 0 || !!row.querySelector("span[id$='-count']:not(.zero-count)");
  }
  // the rows sifted again while the list is on the screen: the deck that was just left, or what is in view, stays where it is
  function settle() {
    var back = window.kcHold && window.kcHold();
    window.kcSift();
    if (back) { back(true); }
  }
  window.kcStays = function (ids, counting, on) {
    window.kcStay = ids;
    window.kcCounting = counting;
    root.classList.toggle("kc-due-only", on);  // (Reset All: the page stays, and wasn't tapped)
    said();
    settle();
    if (window.kcToday) { window.kcToday(); }
  };
  // (inplace.js too, for rows that are put in later)
  window.kcSift = function () {
    var table = document.querySelector("table.kc-decks"), on = root.classList.contains("kc-due-only");
    if (!table || !on && !sifted) { return; }
    var rows = table.querySelectorAll("tr.deck"), below = 0, first = null, i, at, keep;
    for (i = rows.length - 1; i >= 0; i--) {  // from the end: a kept row further out than the last one is that one's parent
      at = level(rows[i]);
      keep = !on || due(rows[i]) || at < below;
      if (keep) { below = at; first = rows[i]; }
      if (rows[i].classList.contains("kc-idle") === keep) { rows[i].classList.toggle("kc-idle", !keep); }
      rows[i].classList.remove("kc-first");
    }
    if (on && first) { first.classList.add("kc-first"); }
    root.classList.toggle("kc-none-due", on && !first && rows.length > 0);
    var none = document.querySelector("#kc-none span");  // (a new day: the rows have the last numbers until RWKV has counted)
    if (none) { none.textContent = window.kcCounting ? "Counting…" : "Nothing due"; }
    sifted = on;
    if (on && watched !== table && window.MutationObserver) {  // (RWKV's counts come one by one after the page)
      watched = table;
      new MutationObserver(function () {
        if (!late) { late = setTimeout(function () { late = null; settle(); }, 150); }
      }).observe(table, {subtree: true, childList: true, characterData: true});
    }
  };
  function put(on) {
    root.classList.toggle("kc-due-only", on);
    said();
    window.kcSift();
    pycmd("kcfind:due:" + (on ? 1 : 0));
  }
  function said() {
    var b = document.getElementById("kc-due-only");
    if (b) { b.setAttribute("aria-pressed", root.classList.contains("kc-due-only")); }
  }
  function start() {
    said();
    var b = document.getElementById("kc-due-only"), all = document.getElementById("kc-show-all");
    if (b) { b.addEventListener("click", function (e) { e.preventDefault(); put(!root.classList.contains("kc-due-only")); }); }
    if (all) { all.addEventListener("click", function (e) { e.preventDefault(); put(false); }); }
  }
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", start); } else { start(); }
})();
