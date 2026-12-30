// The readout's new text (usage/readout.py). The bar is fitted again only when the room the readout needs has changed: a fit
// measures the whole bar, about ten layouts. It is asked for in the same script, so the bar is right before it is drawn.
(function (html, load) {
  var e = document.getElementById("kc-usage");
  if (!e) { return; }
  function room() { var r = e.querySelector(".kc-u-room"); return r ? r.textContent : ""; }
  var was = room();
  e.innerHTML = html;
  e.dataset.load = load;
  if (room() !== was && window.kcFitTop) { kcFitTop(); }
})(__HTML__, __LOAD__);
