// The editor's cursor one character to the left or right (cursorkeys.py).
(function () {
  if (window.kcCursor) { return; }
  var wait = 0, every = 0;
  function active() {
    var a = document.activeElement;
    while (a && a.shadowRoot && a.shadowRoot.activeElement) { a = a.shadowRoot.activeElement; }
    return a;
  }
  function move(by) {
    var a = active(), mirror = a && a.closest && a.closest(".CodeMirror");
    if (!a || a === document.body) { return; }
    if (mirror && mirror.CodeMirror) { mirror.CodeMirror.execCommand(by < 0 ? "goCharLeft" : "goCharRight"); return; }
    var s = window.getSelection();
    if (s && s.modify) { s.modify("move", by < 0 ? "left" : "right", "character"); }
    if (window.kcReveal) { window.kcReveal(); }  // (browseeditor.js: it stays in sight)
  }
  function stop() { clearTimeout(wait); clearInterval(every); wait = every = 0; }
  window.kcCursor = move;
  function key(e) { return e.target && e.target.closest && e.target.closest(".kc-cursor"); }
  document.addEventListener("pointerdown", function (e) {
    var b = key(e);
    if (!b) { return; }
    var by = +b.dataset.by;
    stop();
    move(by);
    wait = setTimeout(function () { every = setInterval(function () { move(by); }, __EVERY__); }, __WAIT__);
  }, true);
  // (nothing else comes of the touch: the field keeps the keyboard)
  ["touchstart", "mousedown", "contextmenu"].forEach(function (t) {
    document.addEventListener(t, function (e) { if (key(e)) { e.preventDefault(); } }, { capture: true, passive: false });
  });
  ["pointerup", "pointercancel", "touchend", "touchcancel", "blur", "pagehide"].forEach(function (t) {
    window.addEventListener(t, stop, true);
  });
  document.addEventListener("visibilitychange", stop);
  var css = document.createElement("style");
  css.textContent = __CSS__;
  document.head.appendChild(css);
})();
