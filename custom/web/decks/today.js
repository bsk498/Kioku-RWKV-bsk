// Due, learning and new in one card over the deck list, learning (red) in the middle. They add up the top-level decks' counts
// (a subdeck's are in its parent's), again when the counts change: RWKV's arrive after the page is drawn.
(function () {
  function num(row, cls) {
    var span = row.querySelector("." + cls);
    var n = span ? parseInt(span.textContent.replace(/[^0-9]/g, ""), 10) : 0;
    return isNaN(n) ? 0 : n;
  }
  function build() {
    var table = document.querySelector("table.kc-decks");
    if (!table) { return; }
    var due = 0, fresh = 0, learn = 0, waiting = false;
    var rows = table.querySelectorAll("tr.deck");
    for (var i = 0; i < rows.length; i++) {
      // (Anki indents a subdeck with no-break spaces)
      var cell = rows[i].querySelector("td.decktd");
      var first = cell && cell.firstChild;
      if (first && first.nodeType === 3 && first.textContent.charAt(0) === "\u00a0") { continue; }
      // "…" while RWKV still works a deck's reviews out: Due waits too, rather than show the other decks' sum and jump
      var review = rows[i].querySelector("[id$='-review-count']");
      if (review && review.textContent.trim() === "\u2026") { waiting = true; }
      due += num(rows[i], "review-count");
      learn += num(rows[i], "learn-count");
      fresh += num(rows[i], "new-count");
    }
    if (window.kcCounting && !(due + learn + fresh)) { waiting = true; }  // (deckfind.py: the last counts' zeros)
    var card = document.getElementById("kc-today");
    if (!card) {
      card = document.createElement("div");
      card.id = "kc-today";
      table.parentNode.insertBefore(card, table);
    }
    var tiles = [["kc-due", waiting ? "\u2026" : due, "Due"], ["kc-learn", learn, "Learning"], ["kc-new", fresh, "New"]];
    var html = tiles.map(function (t) {
      return '<div class="kc-tile ' + t[0] + (t[1] === 0 ? " kc-zero" : "") + '"><b>' + t[1] + '</b><span>' +
             t[2] + '</span></div>';
    }).join("");
    // nothing left anywhere says so, rather than three grey zeros
    if (!waiting && rows.length && !(due + learn + fresh)) {
      html = '<div class="kc-done"><i></i><b>All Caught Up</b><span>No cards are due right now.</span></div>';
    }
    // each RWKV update changes the table: the card is laid out again only when its figures change
    if (card.kcHtml !== html) { card.innerHTML = html; card.kcHtml = html; }
  }
  // (inplace.js, for rows that are put in later)
  window.kcToday = build;
  var waiting = null;
  function later() { if (!waiting) { waiting = setTimeout(function () { waiting = null; build(); }, 150); } }
  function start() {
    build();
    var table = document.querySelector("table.kc-decks");
    if (table && window.MutationObserver) {
      new MutationObserver(later).observe(table, {subtree: true, childList: true, characterData: true});
    }
  }
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", start); } else { start(); }
})();
