// A finger held on the card for half a second opens a short menu (cardhold.py)
(function () {
  if (window.kcHold) { return; }
  var on = __ON__, text = false, held = false, timer = null, at = null;
  var OWN = "a, button, input, textarea, select, audio, video, [contenteditable=true], [onclick]";
  var root = document.documentElement, q = window._showQuestion;
  function set() { root.classList.toggle("kc-hold", on && !text); }
  function stop() { if (timer) { clearTimeout(timer); timer = null; } }
  window.kcHold = function (v) { on = v; set(); };
  window.kcHoldText = function () { text = true; set(); };  // Select Text: iOS's own hold, until the next card
  if (q) {
    window._showQuestion = function () {
      stop();
      if (text) { text = false; set(); }
      return q.apply(this, arguments);
    };
  }
  // the finger that opened the menu does nothing else as it lifts (gestures.js's swipes)
  window.addEventListener("touchstart", function () { held = false; }, {passive: true, capture: true});
  window.addEventListener("touchend", function (e) {
    if (held) { held = false; e.stopPropagation(); }
  }, {passive: true, capture: true});
  document.addEventListener("touchstart", function (e) {
    stop();
    if (!on || text || e.touches.length !== 1 || !e.target.closest || e.target.closest(OWN)) { return; }
    at = [e.touches[0].clientX, e.touches[0].clientY, e.target];
    timer = setTimeout(open, 500);
  }, {passive: true});
  function open() {
    timer = null;
    if (kcFloats(at[2])) { return; }  // another add-on's box over the card keeps its own touches
    if (window.kcGradeStop) { kcGradeStop(); }
    held = true;
    pycmd("kc-hold:menu");
  }
  document.addEventListener("touchmove", function (e) {
    if (timer && (Math.abs(e.touches[0].clientX - at[0]) > 8 || Math.abs(e.touches[0].clientY - at[1]) > 8)) { stop(); }
  }, {passive: true});
  document.addEventListener("touchend", stop, {passive: true});
  document.addEventListener("touchcancel", stop, {passive: true});
  set();
})();
