// Taps and swipes on the card, and the round Tools button in its corner (gestures.py)
(function () {
  var cfg = __CONFIG__;
  var side = "q", turn = 0;
  var INTERACTIVE = "a, button, input, textarea, select, label, summary, details, video, audio, " +
    "[onclick], [contenteditable=''], [contenteditable=true], [role=button], #kc-tools";
  var tools = null;

  function placeTools() {
    if (!document.body) { return; }
    if (!tools) {
      tools = document.createElement("button");
      tools.id = "kc-tools";
      tools.setAttribute("aria-label", "Tools");
      tools.innerHTML = __ICON__;
      tools.addEventListener("click", function (e) {
        e.preventDefault(); e.stopPropagation(); pycmd("kc-gesture:tools");
      });
      document.body.appendChild(tools);
    }
    tools.hidden = !cfg.tools;
    tools.className = cfg.position === "left" ? "kc-left" : "kc-right";
    keepClear();
  }

  // never under the Remaining Time box (bar.js): just above it while it is where the button would be, or just under it when
  // there is no room above
  var box = null, asked = false;
  function keepClear() {
    if (!tools || tools.hidden || asked) { return; }
    asked = true;
    requestAnimationFrame(function () {
      asked = false;
      var up = 14, size = 42, gap = 10;
      var b = box && box.firstElementChild ? box.getBoundingClientRect() : null, t = tools.getBoundingClientRect();
      // where the room for the button ends, by the button itself: behind the capsules it isn't the page's end
      var h = t.bottom + (parseFloat(getComputedStyle(tools).bottom) || 0);
      if (b && b.width && b.left < t.right + gap && b.right > t.left - gap &&
          b.bottom > h - up - size - gap && b.top < h - up + gap) {
        up = h - b.top + gap;
        if (up + size > h - gap) { up = Math.max(gap, h - b.bottom - gap - size); }
      }
      var want = up === 14 ? "" : Math.round(up) + "px";
      if (tools.style.bottom !== want) { tools.style.bottom = want; }
    });
  }
  function watchBox() {
    box = document.querySelector(".rt-bar.rt-fixed");
    if (!box) { return false; }
    new MutationObserver(keepClear).observe(box, { attributes: true, attributeFilter: ["class", "style"] });
    if (window.ResizeObserver) { new ResizeObserver(keepClear).observe(box); }
    keepClear();
    return true;
  }
  function findBox() {
    if (watchBox()) { return; }
    var seen = new MutationObserver(function () { if (watchBox()) { seen.disconnect(); } });
    seen.observe(document.body, { childList: true });
  }
  window.addEventListener("resize", keepClear);
  window.kcGestures = function (c) { cfg = c; placeTools(); };

  // which side of the card is showing
  var showQ = window._showQuestion, showA = window._showAnswer;
  if (showQ) { window._showQuestion = function () { side = "q"; turn++; return showQ.apply(this, arguments); }; }
  if (showA) { window._showAnswer = function () { side = "a"; turn++; return showA.apply(this, arguments); }; }

  var start = null;
  document.addEventListener("touchstart", function (e) {
    if (e.touches.length !== 1 || !(cfg.taps || cfg.swipes)) { start = null; return; }
    // the next side is on its way, and Anki has the card inert until it's there
    var qa = document.getElementById("qa");
    if (qa && qa.hasAttribute("inert")) { start = null; return; }
    var t = e.touches[0];
    start = {
      x: t.clientX, y: t.clientY, time: Date.now(), sx: window.scrollX, sy: window.scrollY, turn: turn, target: e.target,
    };
  }, { passive: true });
  document.addEventListener("touchmove", function (e) {
    if (e.touches.length !== 1) { start = null; }
  }, { passive: true });
  document.addEventListener("touchcancel", function () { start = null; }, { passive: true });
  document.addEventListener("touchend", function (e) {
    var s = start; start = null;
    // another side has come since the finger did: it was meant for the one before
    if (!s || s.turn !== turn || !e.changedTouches.length) { return; }
    // First what the touch could be, from its numbers alone. Most touches are scrolls, and a tap where its zone does nothing
    // (the answer side's, by default) is nothing either: those end here, before any style is looked up
    var t = e.changedTouches[0];
    var dx = t.clientX - s.x, dy = t.clientY - s.y, dt = Date.now() - s.time;
    var way = dx < 0 ? "left" : "right";
    var swipe = cfg.swipes && Math.abs(dx) > 70 && dt < 600 && Math.abs(dx) > 2 * Math.abs(dy) &&
      (cfg.swipe[way] || "none") !== "none" && !(window.kcGrading && kcGrading(s.x));
    var zone = null;
    if (!swipe && cfg.taps && dt < 350 && Math.abs(dx) < 10 && Math.abs(dy) < 10) {
      var w = window.innerWidth;
      zone = side === "q" ? "question" : (s.x < w / 3 ? "left" : (s.x > 2 * w / 3 ? "right" : "center"));
      if (!cfg.zones[zone] || cfg.zones[zone] === "none") { zone = null; }
    }
    if (!swipe && !zone) { return; }
    if (Math.abs(window.scrollY - s.sy) > 2 || Math.abs(window.scrollX - s.sx) > 2) { return; }
    if (s.target.closest && s.target.closest(INTERACTIVE)) { return; }
    // a cloze only where the note type makes it something to tap; Anki's plain [...] is part of the card, and a tap on it
    // shows the answer like one beside it
    var cloze = s.target.closest && s.target.closest(".cloze");
    if (cloze && getComputedStyle(cloze).cursor === "pointer") { return; }
    if (kcFloats(s.target)) { return; }
    var sel = window.getSelection && window.getSelection();
    if (sel && String(sel).length) { return; }
    if (swipe) {
      if (kcSideways(s.target)) { return; }
      var edge = cfg.edge && way === "right" && s.x <= 28;
      if (!edge && cfg.swipe[way] === "show" && window.kcGradeSwiped) { kcGradeSwiped(); }
      pycmd("kc-gesture:swipe-" + (edge ? "edge" : way));
      return;
    }
    pycmd("kc-gesture:tap-" + zone);
  }, { passive: true });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () { placeTools(); findBox(); });
  } else { placeTools(); findBox(); }
})();
