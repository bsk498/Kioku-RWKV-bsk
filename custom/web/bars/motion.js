// The main pages' part of motion.py: the switches as classes on the root (kcMotion), a card that comes in moving, the edge of a
// scrolled page.
(function () {
  if (window.kcMotion) { return; }
  var root = document.documentElement;
  window.kcMotion = function (c) {
    root.classList.toggle("kc-m-press", !!c.press);
    root.classList.toggle("kc-m-fade", !!c.fade);
    root.classList.toggle("kc-m-flip", !!c.fade && c.anim === "flip");
    root.classList.toggle("kc-m-slide", !!c.fade && c.anim === "slide");
    root.classList.toggle("kc-m-shadow", !!c.shadow);
    root.classList.toggle("kc-m-float", !!c.float);
  };
  window.kcMotion(__CONFIG__);
  document.addEventListener("touchstart", function () {}, {passive: true});  // (:active on iOS)
  function fadeIn(el) {
    if (!el || !el.classList) { return; }
    el.classList.remove("kc-fade-in");
    void el.offsetWidth;  // (start it again)
    el.classList.add("kc-fade-in");
  }
  function after(node, stop) {  // what comes after the answer line, up to #qa
    var out = [];
    for (var n = node; n && n !== stop; n = n.parentElement) {
      for (var s = n.nextElementSibling; s; s = s.nextElementSibling) { out.push(s); }
    }
    return out;
  }
  document.addEventListener("animationend", function (e) {
    if (/^kc-(fade|flip|slide|rise)-in$/.test(e.animationName) && e.target.classList) { e.target.classList.remove("kc-fade-in"); }
  }, true);
  var side = "q";
  function fade() {
    if (!root.classList.contains("kc-m-fade")) { return; }
    var qa = document.getElementById("qa");
    if (!qa) { return; }
    root.classList.toggle("kc-m-a", side === "a");
    if (side === "q" || root.classList.contains("kc-m-flip")) { fadeIn(qa); return; }
    // the answer: only what is under the answer line, so the question doesn't blink
    qa.classList.remove("kc-fade-in");
    var line = document.getElementById("answer");
    if (line) { after(line, qa).forEach(fadeIn); }
  }
  var showQ = window._showQuestion, showA = window._showAnswer, queue = window._queueAction;
  // begun as the card's HTML goes in, before it is drawn (after that it would show, vanish and fade)
  var due = false;
  function begin() { if (due) { due = false; try { fade(); } catch (e) {} } }
  var card = document.getElementById("qa");
  if (card && window.MutationObserver) { new MutationObserver(begin).observe(card, {childList: true}); }
  function wrap(fn, s) {
    return function () {
      side = s;
      due = true;
      var r = fn.apply(this, arguments);
      if (typeof queue === "function") { queue(function () { due = false; if (window.kcCome) { window.kcCome(); } }); }
      else if (window.kcCome) { window.kcCome(); }
      return r;
    };
  }
  if (typeof showQ === "function") { window._showQuestion = wrap(showQ, "q"); }
  if (typeof showA === "function") { window._showAnswer = wrap(showA, "a"); }
  var shade = null, scrolled = false;
  function check(e) {
    var t = e && e.target, el = (!t || t === document) ? document.scrollingElement : t;
    var now = !!(el && el.scrollTop > 2);
    if (now === scrolled) { return; }
    scrolled = now;
    if (!shade && document.body) {
      shade = document.createElement("div");
      shade.id = "kc-scroll-shadow";
      shade.setAttribute("aria-hidden", "true");
      document.body.appendChild(shade);
    }
    root.classList.toggle("kc-scrolled", now);
  }
  document.addEventListener("scroll", check, {passive: true, capture: true});
})();
