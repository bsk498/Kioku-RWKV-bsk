// The cards' text size, changed while one is on the screen (cardtext.py). The line in the middle of the screen, or of
// what a pinch has left of it, stays where it is: a letter of it is looked at before and after, and the page scrolled
// by the difference. At the top of the page nothing has to be kept.
(function (z) {
  var qa = document.getElementById("qa"), at = null;
  // what is there: a letter, or a picture (then the point in it)
  function find() {
    var v = visualViewport, x = v.offsetLeft + v.width / 2, y = v.offsetTop + v.height * .4;
    var c = document.caretRangeFromPoint(x, y), n = c && c.startContainer;
    if (n && n.nodeType === 3 && n.length && qa.contains(n)) {
      var from = Math.min(c.startOffset, n.length - 1);
      c.setStart(n, from);
      c.setEnd(n, from + 1);
      at = function () { return c.getBoundingClientRect().top; };
      return;
    }
    var e = document.elementFromPoint(x, y);
    if (!e || !qa.contains(e)) { return; }
    var r = e.getBoundingClientRect(), part = r.height ? (y - r.top) / r.height : 0;
    at = function () { var now = e.getBoundingClientRect(); return now.top + part * now.height; };
  }
  try { if (qa && scrollY > 0) { find(); } } catch (e) { at = null; }
  var was = at ? at() : 0;
  document.documentElement.style.setProperty("--kc-zoom", z);
  if (!qa) { return; }
  qa.style.zoom = z;
  var by = at ? at() - was : 0;
  if (Math.abs(by) >= 1) { scrollBy({top: by, behavior: "instant"}); }
})(__ZOOM__);
