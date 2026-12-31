// Bars that step aside (roomy.py): a handle at the card's top edge while the top bar is away, and the tap that brings the bars
// back. kcBars(what Python says is away now)
(function () {
  if (window.kcBars) { return; }
  var c = {top: false, bottom: false, mode: "off"}, s = null, hint = null;
  var TAPPED = "a, button, input, textarea, select, audio, video, [onclick], [role=button], .rt-tab";
  window.kcBars = function (n) {
    c = n;
    if (!hint && n.top) {
      hint = document.createElement("div");
      hint.id = "kc-peek";
      hint.setAttribute("aria-hidden", "true");
      document.body.appendChild(hint);
    }
    if (hint) { hint.hidden = !n.top; }
    document.documentElement.classList.toggle("kc-top-away", n.top);
    if (window.kcJoinAway) { kcJoinAway(n.bottom); }
  };
  window.addEventListener("touchstart", function (e) {
    var t = e.touches[0];
    s = c.mode !== "off" && e.touches.length === 1 ? {x: t.clientX, y: t.clientY, at: Date.now()} : null;
  }, {passive: true, capture: true});
  window.addEventListener("touchend", function (e) {
    var a = s; s = null;
    if (!a || !e.changedTouches.length) { return; }
    var t = e.changedTouches[0];
    if (Math.abs(t.clientX - a.x) > 10 || Math.abs(t.clientY - a.y) > 10 || Date.now() - a.at > 400) { return; }
    if (e.target.closest && e.target.closest(TAPPED)) { return; }
    if (a.y < 44 || (c.bottom && a.y > innerHeight - 44)) { e.stopPropagation(); pycmd("kc-bars:peek"); }
  }, {passive: true, capture: true});
})();
