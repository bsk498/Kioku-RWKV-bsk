// The bar's page says how tall it is ("kcansh:<height>:<width it is laid out for>"), at every change (a side shown, a
// setting, the phone turned, the Remaining Time box joining), and once more when its view is another height than that.
// Asked from Python instead, it would answer with the home indicator's inset away now and then, and the capsule would sit
// high or low until the review was opened again.
(function () {
  var root = document.documentElement, said = "", again = "", going = false;
  // (the width the page is laid out for: the phone's innerWidth follows the zoom a little later)
  function wide() { return root.clientWidth || window.innerWidth; }
  function tell(force) {
    var h = root.offsetHeight, w = wide(), now = h + ":" + w;
    if (h < 8 || w < 100 || !window.pycmd || (now === said && !force)) { return; }
    said = now;
    pycmd("kcansh:" + now);
  }
  function start() {
    if (going) { return; }
    going = true;
    tell(false);
    if (window.ResizeObserver) { new ResizeObserver(function () { tell(false); }).observe(root, {box: "border-box"}); }
    window.addEventListener("resize", function () {
      // (turned: the observer says it, once the bar's parts are where this width has them)
      if (said && Math.abs(said.split(":")[1] - wide()) > 40) { return; }
      var seen = window.innerHeight;
      if (seen < 8 || Math.abs(seen - root.offsetHeight) < 2) { again = ""; return; }
      // once for each pair of heights: never back and forth
      var key = seen + ":" + root.offsetHeight + ":" + wide();
      if (key !== again) { again = key; tell(true); }
    });
    // (a bar that WebKit scrolled, for the keyboard or a stray drag, stayed off its place)
    window.addEventListener("scroll", function () { if (window.scrollY) { window.scrollTo(0, 0); } }, {passive: true});
  }
  // As soon as the page is whole, not with its first frame: the bar opens before it is drawn. Not earlier: Kioku's scripts
  // for a page's end (the zoom, which changes the height, and pycmd) come first
  if (document.readyState === "loading") {
    document.addEventListener("readystatechange", function () {
      if (document.readyState === "complete") { start(); } else { setTimeout(start, 0); }
    });
  } else { start(); }
})();
