// The phone was turned: a page says that it has its new width and has kept it for a few frames (turning.py). WAS: its old width,
// where Python knows it; WIDE: whether it will be wider than high, or null.
(function (n, was, wide) {
  var began = performance.now(), last = "", same = 0;
  function look() {
    var w = window.innerWidth, now = w + "," + window.innerHeight, spent = performance.now() - began;
    same = now === last ? same + 1 : 0;
    last = now;
    var old = was ? Math.abs(w - was) < 2 : wide === null ? spent < 100 : (w > window.innerHeight) !== wide;
    if (spent < 600 && (old || same < 2 || window.rtBar && rtBar.turning && rtBar.turning())) { requestAnimationFrame(look); return; }
    pycmd("kc-turned:" + n);
  }
  requestAnimationFrame(look);
})(__TURN__, __WAS__, __WIDE__);
