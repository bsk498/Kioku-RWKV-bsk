// A card pinched larger is at the page's own size again with the next one (cardzoom.py)
(function () {
  var v = window.visualViewport, qa = document.getElementById("qa"), q = window._showQuestion;
  if (window.kcPinchEnds || !v || !qa || !q) { return; }
  var card = "", big = false, answered = false, waits = null, base = 99, theirs = false, kept = "", set = "";
  // as swipegrade.js has it: the page's own scale is Kioku's text and interface size, and from 1 % above it a finger moves
  // the page instead of grading
  function own() { base = Math.min(base, v.scale); return Math.max(base, window.__kiokuZoom || 0); }
  // A card that brings a viewport of its own (`theirs`) sets the page's size with it, and that is no pinch. The page
  // keeps it after the card, so the next one without is put back as after a pinch
  var TAG = /<meta\s[^>]*viewport/i;
  function pinched() { return !theirs && v.scale > own() * 1.01; }
  own();
  v.addEventListener("resize", function () {
    if (pinched() === big) { return; }
    big = !big;
    pycmd("kc-pinch:" + (big ? "on" : "off"));
  });
  // The page's own way back: for a moment it allows no larger scale (and no smaller one, if a card's viewport left it at
  // one). In the same step as the new card comes in, so that card is never seen large. The place on the page is Anki's:
  // it starts each card at the top left
  function back() {
    // (to the size of the card's own viewport, if it brings one)
    var mine = qa.querySelector('meta[name="viewport" i]'), m = mine || document.querySelector('meta[name="viewport"]');
    var to = mine && parseFloat(mine.content.split(/initial-scale\s*=/i)[1]) || own(), at = v.scale;
    if (m) {
      if (m.content !== set) { kept = m.content; }  // (else the last card's is still there)
      m.content = set = kept + (at < to ? ", minimum-scale=" + to : "") + ", maximum-scale=" + to;
    }
    setTimeout(function () {
      if (m && m.content === set) { m.content = kept; }  // (else Kioku has set another size since)
      pycmd("kc-pinch:" + (pinched() ? "still" : "back") + ":" + at.toFixed(3) + ":" + to.toFixed(3));
    }, 200);
  }
  window.kcPinchEnds = function () { answered = true; };  // (the same card may come again: it is another turn)
  window._showQuestion = function (_q, _a, _body, context) {
    var next = String(context || "").split(":")[2] || "";  // question:how many so far:the card's id
    var left = theirs, ends = pinched() && (answered || !next || next !== card);
    theirs = TAG.test(String(_q) + _a);
    if ((left ? !theirs : ends) && !waits) {
      waits = new MutationObserver(function () { waits.disconnect(); waits = null; back(); });
      waits.observe(qa, {childList: true});
    }
    card = next;
    answered = false;
    return q.apply(this, arguments);
  };
})();
