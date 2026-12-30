// Where on the answer bar's capsule Remaining Time's box is ("line": across it, "left", "right": at that end, "": not on
// it): in <html data-kc-join>, for the box's own look, and as kc-join: messages, for the answer bar's page. Said only
// when it changes: the box moved, hidden or turned off, the phone turned. It goes by where the add-on puts the box (its
// class and its height), not by where it is drawn once joined, and looks only when the box's class or style changes.
(function () {
  if (window.kcJoin) { return; }
  var may = false, box = null, said = null, away = false, asked = false, root = document.documentElement;
  function where() {
    if (!box || away || box.classList.contains("rt-hidden") || box.classList.contains("rt-dragging") || !may) { return ""; }
    var c = box.className;
    if (/rt-r-bottom/.test(c)) { return "line"; }
    var side = /rt-r-(left|right)-column/.exec(c), h = window.innerHeight;
    if (!side || !h) { return ""; }
    var s = box.style, v = (window.innerWidth > h && s.getPropertyValue("--rt-vpos-land")) || s.getPropertyValue("--rt-vpos");
    return h * (1 - parseFloat(v || "50") / 100) - box.offsetHeight / 2 < 14 ? side[1] : "";
  }
  function look() {
    asked = false;
    // (not drawn yet: the bar has what is coming, rtbox._coming)
    if (!box && said === null) { return; }
    var now = where();
    if (now === said) { return; }
    said = now;
    if (now) { root.setAttribute("data-kc-join", now); } else { root.removeAttribute("data-kc-join"); }
    pycmd("kc-join:" + now);
  }
  function soon() { if (!asked) { asked = true; requestAnimationFrame(look); } }
  function find() {
    box = document.querySelector(".rt-bar.rt-fixed");
    if (!box) { return false; }
    new MutationObserver(soon).observe(box, {attributes: true, attributeFilter: ["class", "style"]});
    if (window.ResizeObserver) { new ResizeObserver(soon).observe(box); }
    look();
    return true;
  }
  window.kcJoin = function (m) { may = m; soon(); };
  window.kcJoinAway = function (gone) { if (gone !== away) { away = gone; look(); } };
  window.addEventListener("resize", soon);
  new MutationObserver(soon).observe(root, {attributes: true, attributeFilter: ["class"]});
  if (!find()) {
    var seen = new MutationObserver(function () { if (find()) { seen.disconnect(); } });
    seen.observe(document.body, {childList: true});
  }
})();
