// Sent with the deck list (deckmenu.py): as a row starts to move sideways it asks for deckmenu.js, and keeps the finger that
// asked for it (kcDeckFrom).
(function () {
  var t = null, asked = false;
  document.addEventListener("touchstart", function (e) {
    var r = !asked && e.touches.length === 1 && e.target.closest && e.target.closest("tr.deck");
    t = r && r.id ? {row: r, x: e.touches[0].clientX, y: e.touches[0].clientY, t: Date.now(), o: null} : null;
  }, {passive: true});
  document.addEventListener("touchmove", function (e) {
    if (!t || asked || window.kcHeld) { return; }
    var dx = Math.abs(e.touches[0].clientX - t.x);
    if (dx > 5 && dx > Math.abs(e.touches[0].clientY - t.y)) { asked = true; window.kcDeckFrom = t; pycmd("kcdk:load"); }
  }, {passive: true});
  function up() { window.kcDeckFrom = null; }
  document.addEventListener("touchend", up, {passive: true});
  document.addEventListener("touchcancel", up, {passive: true});
})();
