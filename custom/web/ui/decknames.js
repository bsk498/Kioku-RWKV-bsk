// The deck list for VoiceOver (ui/a11y.py): each row a sentence, again after a count changes.
(function () {
  function text(row, cls) { var e = row.querySelector("." + cls); return e ? e.textContent.trim() : ""; }
  function name() {
    document.querySelectorAll("tr.deck").forEach(function (row) {
      var a = row.querySelector("a.deck"), o = row.querySelector(".opts a"), said = [];
      if (!a) { return; }
      [["new-count", "new"], ["learn-count", "learning"], ["review-count", "due"]].forEach(function (c) {
        var n = text(row, c[0]);
        if (n && n !== "0") { said.push(n === "…" ? c[1] + " being counted" : n + " " + c[1]); }
      });
      a.setAttribute("aria-label", [a.textContent.trim()].concat(said.length ? said : ["nothing due"]).join(", "));
      row.querySelectorAll("td[align=end]").forEach(function (td) { td.setAttribute("aria-hidden", "true"); });
      if (o) { o.setAttribute("role", "button"); o.setAttribute("aria-label", "Options for " + a.textContent.trim()); }
    });
    var today = document.getElementById("kc-today");
    if (today) { today.setAttribute("role", "group"); today.setAttribute("aria-label", "Today"); }
  }
  var wait = null;
  function start() {
    name();
    var table = document.querySelector("table.kc-decks, table:has(.decktd)");
    if (table && window.MutationObserver) {
      new MutationObserver(function () { clearTimeout(wait); wait = setTimeout(name, 200); })
        .observe(table, {subtree: true, childList: true, characterData: true});
    }
  }
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", start); } else { start(); }
})();
