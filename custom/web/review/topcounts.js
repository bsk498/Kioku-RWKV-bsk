// The due counts in the top bar's page, as they are now. The bar is fitted again only when they came, went or changed
// length: a fit measures it.
(function (counts) {
  var tray = document.querySelector(".left-tray"), here = document.getElementById("kc-tcounts");
  if (!tray || (!here && !counts)) { return; }
  if (!here) {
    var item = document.createElement("div");
    item.className = "tray-item";
    here = document.createElement("span");
    here.id = "kc-tcounts";
    item.appendChild(here);
    tray.appendChild(item);
  }
  var length = here.textContent.length;
  here.innerHTML = counts;
  if (here.textContent.length !== length && window.kcFitTop) { kcFitTop(); }
})(__COUNTS__);
