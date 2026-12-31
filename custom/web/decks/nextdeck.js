// The finished deck's page (nextdeck.py): the button that goes on to the next deck, over the page's links. A listener, not an onclick:
// the page's script policy blocks those.
(function () {
  function add() {
    var here = document.querySelector(".congrats"), links = document.querySelector(".kc-actions"), b = document.getElementById("kc-next");
    if (b) { b.remove(); }
    b = document.createElement("button");
    b.id = "kc-next"; b.type = "button"; b.innerHTML = __TEXT__;
    b.setAttribute("aria-label", __SAID__);
    b.addEventListener("click", function () { b.disabled = true; pycmd("kcnext:" + __DID__); });
    if (links) { links.before(b); } else if (here) { here.after(b); } else { document.body.appendChild(b); }
  }
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", add); } else { add(); }
})();
