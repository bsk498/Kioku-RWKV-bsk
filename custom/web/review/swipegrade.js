// Grade by swiping the card (swipegrade.py): the card follows the finger, a badge names the grade it would get
(function () {
  if (window.kcGrade) { return; }
  var c = __CONFIG__, side = "q", s = null, badge = null, root = document.documentElement, base = 99;
  var wide = false;  // the last answer was
  var TAPPED = "button, input, textarea, select, audio, video, [role=button], [contenteditable=true]";
  window.kcGrade = function (n) { c = n; fit(); };
  var q = window._showQuestion, a = window._showAnswer;
  // zoomed in, or wider than the screen: a finger sideways is there to see the rest
  function moves() {
    var v = window.visualViewport, p = document.scrollingElement || root;
    if (v) { base = Math.min(base, v.scale); }  // the page's own scale: Kioku's text and interface size
    return (v && v.scale > Math.max(base, window.__kiokuZoom || 0) * 1.01) || p.scrollWidth > p.clientWidth + 2;
  }
  function mark() { root.classList.toggle("kc-sg-a", !!c.on && side === "a" && !wide); }
  function fit() { wide = moves(); mark(); }
  moves();
  // An answer that a swipe has shown (gestures.js says so): another swipe right behind it was for the question too, when
  // nothing seemed to happen, or came before the answer could be read. It grades once the answer is up for READ_MS
  var READ_MS = 350, swiped = false, from = 0, card = document.getElementById("qa");
  window.kcGradeSwiped = function () { swiped = true; };
  function read() { from = swiped && side === "a" ? Date.now() + READ_MS : 0; }
  // Anki has the card inert until its new side is on the screen
  function coming() { return !!card && card.hasAttribute("inert"); }
  if (card) {
    new MutationObserver(function () {
      if (!coming()) { read(); }
    }).observe(card, {attributes: true, attributeFilter: ["inert"]});
  }
  function turned(to) {
    side = to;
    if (to === "q") { swiped = false; }
    read();
    kcGradeStop();
    mark();  // (with the side's own drawing, not as one more after it; what it measures comes once the card is there)
    if (c.on && to === "a") { setTimeout(fit, 120); }
  }
  // gestures.js asks: a swipe on the answer grades or does nothing, also on a card wider than the screen, where it doesn't go
  // back to the decks either. From the left edge it is still theirs
  window.kcGrading = function (x) { return !!c.on && side === "a" && x > 28; };
  window.kcGradeStop = function () { if (s && s.live) { home(); } s = null; };
  if (window.visualViewport) { visualViewport.addEventListener("resize", fit); }
  document.addEventListener("load", function () { if (side === "a") { fit(); } }, true);  // a picture came in
  if (q) { window._showQuestion = function () { turned("q"); return q.apply(this, arguments); }; }
  if (a) { window._showAnswer = function () { turned("a"); return a.apply(this, arguments); }; }
  function pick(dx) {
    var far = Math.min(300, innerWidth * .56), d = Math.abs(dx);
    return d < 84 ? "" : dx > 0 ? (d > far ? "easy" : "good") : (d > far ? "hard" : "again");
  }
  function show(name, dx) {
    if (!badge) {
      badge = document.createElement("div");
      badge.id = "kc-sg";
      badge.setAttribute("aria-hidden", "true");
      document.body.appendChild(badge);
    }
    if (name) {
      badge.textContent = c.words[name];
      badge.style.background = c.colours[name];
      badge.style.left = dx > 0 ? "24px" : "auto";
      badge.style.right = dx > 0 ? "auto" : "24px";
    }
    badge.classList.toggle("kc-on", !!name);
  }
  function home() {
    var qa = document.getElementById("qa");
    if (qa) {
      qa.classList.add("kc-sg-back");
      qa.style.transform = "";
      setTimeout(function () { qa.classList.remove("kc-sg-back"); }, 240);
    }
    show("", 0);
  }
  window.addEventListener("touchstart", function (e) {
    var t = e.touches[0];
    if (s && s.live) { home(); }
    s = c.on && side === "a" && !coming() && Date.now() >= from && e.touches.length === 1 && t.clientX > 28
      ? {x: t.clientX, y: t.clientY, el: e.target, live: false, name: ""} : null;
  }, {passive: true, capture: true});
  window.addEventListener("touchmove", function (e) {
    if (!s) { return; }
    var t = e.touches[0], dx = t.clientX - s.x, dy = t.clientY - s.y;
    if (!s.live) {
      if (Math.abs(dy) > 12 && Math.abs(dy) > Math.abs(dx)) { s = null; return; }
      if (Math.abs(dx) < 18 || Math.abs(dx) < 1.8 * Math.abs(dy)) { return; }
      var sel = window.getSelection && String(window.getSelection());
      if (sel || moves() || (s.el.closest && s.el.closest(TAPPED)) || kcFloats(s.el) || kcSideways(s.el)) { s = null; return; }
      s.live = true;
    }
    var qa = document.getElementById("qa"), name = pick(dx);
    if (qa) { qa.style.transform = "translateX(" + (dx * .28).toFixed(1) + "px)"; }
    if (name !== s.name) { s.name = name; show(name, dx); if (name) { pycmd("kc-grade:tick"); } }
  }, {passive: true, capture: true});
  function end(e) {
    var d = s; s = null;
    if (!d || !d.live) { return; }
    e.stopPropagation();
    home();
    if (d.name && e.type === "touchend") { pycmd("kc-grade:" + d.name); }
  }
  window.addEventListener("touchend", end, {passive: true, capture: true});
  window.addEventListener("touchcancel", end, {passive: true, capture: true});
})();
