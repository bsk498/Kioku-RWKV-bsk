// The capsules (capsules.py). One listener, not onclick attributes: the congrats page is one of Anki's pages
// with a script policy, which blocks those.
(function () {
  document.addEventListener("click", function (e) {
    var link = e.target.closest && e.target.closest(".kc-actions a[data-kc]");
    if (!link) { return; }
    e.preventDefault();
    pycmd(link.getAttribute("data-kc"));
  });
  // (at a page's end what an add-on puts there later stays above them)
  window.addEventListener("load", function () {
    var card = document.querySelector(".kc-actions");
    if (card && card.parentNode === document.body && document.body.lastElementChild !== card) {
      document.body.appendChild(card);
    }
  });
})();
