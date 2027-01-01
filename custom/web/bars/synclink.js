// Sync's link keeps its size and its height in the bar while its symbol turns (toplinks.py tells it just before). The symbol is out
// of the flow then. Where a theme draws icons for the links, the symbol may have been what held this one's line: the link shrank
// and sat 8 px under the others. How a theme builds its icons isn't known, so the link is measured against the bar's middle.
window.kcSyncTurns = function (turns) {
  var link = document.getElementById("sync"), turning = document.getElementById("sync-spinner"), bar = document.querySelector(".header");
  if (!link || !turning || !bar) { return; }
  if (!turns) { link.classList.remove("kc-held"); link.style.minWidth = link.style.translate = ""; return; }
  if (turning.classList.contains("spin")) { return; }
  function middle(e) { var r = e.getBoundingClientRect(); return (r.top + r.bottom) / 2; }
  var wide = link.getBoundingClientRect().width;
  turning.classList.add("spin");
  if (wide - link.getBoundingClientRect().width > 2) { link.classList.add("kc-held"); link.style.minWidth = wide + "px"; }
  var off = middle(bar) - middle(turning);
  if (Math.abs(off) > 1.5) { link.classList.add("kc-held"); link.style.translate = "0 " + off + "px"; }
};
