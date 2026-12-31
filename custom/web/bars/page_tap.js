// The deck list: where a deck is tapped, for the page that comes (page_from.js).
document.addEventListener("click", function (e) {
  if (e.target.closest && e.target.closest("tr.deck, .kc-hit, #kc-tools a, .kc-actions a")) {
    try { sessionStorage.setItem("kcFrom", String(Math.round(e.clientY))); } catch (x) {}
  }
}, true);
