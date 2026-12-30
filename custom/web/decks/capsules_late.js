// The capsules put into a page that is already there: the congrats page (congrats.py).
(function () {
  function add() {
    if (!document.querySelector(".kc-actions")) { document.body.insertAdjacentHTML("beforeend", __ROW__); }
  }
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", add); } else { add(); }
})();
