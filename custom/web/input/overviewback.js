// A deck's page: a quick swipe sideways, for gestures.py (one set to go back returns to the deck list)
(function () {
  var start = null;
  document.addEventListener("touchstart", function (e) {
    if (e.touches.length !== 1 || e.target.closest(".kc-days")) { start = null; return; }  // (along the heat map: heatmap.js)
    var t = e.touches[0];
    start = { x: t.clientX, y: t.clientY, time: Date.now(), sx: window.scrollX };
  }, { passive: true });
  document.addEventListener("touchend", function (e) {
    var s = start; start = null;
    if (!s || !e.changedTouches.length) { return; }
    var t = e.changedTouches[0], dx = t.clientX - s.x, dy = t.clientY - s.y;
    if (Math.abs(dx) > 70 && Date.now() - s.time < 600 && Math.abs(dx) > 2 * Math.abs(dy) &&
        window.scrollX === s.sx) {
      pycmd("kc-gesture:swipe-" + (dx < 0 ? "left" : "right"));
    }
  }, { passive: true });
})();
