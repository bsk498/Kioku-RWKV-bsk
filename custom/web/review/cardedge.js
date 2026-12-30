// The card's own colour, said to cardedge.py when it changes: the body's background, else the root's
(function () {
  function colour(el) {
    var c = getComputedStyle(el).backgroundColor || "";
    return /^rgba\(.*,\s*0\)$/.test(c) || c === "transparent" ? "" : c;
  }
  function look() {
    var body = document.body, root = document.documentElement, c = colour(body) || colour(root);
    // what the card fades into under a capsule (motion.py): nothing over a card with a picture behind it
    var picture = [body, root].some(function (el) { return getComputedStyle(el).backgroundImage !== "none"; });
    root.style.setProperty("--kc-edge", c && !picture ? c : "transparent");
    if (c && c !== window.kcCardBg) { window.kcCardBg = c; pycmd("kc-cardbg:" + c); }
  }
  // a fault here never reaches Anki's queue, where it would stop every later card
  function check() { try { look(); } catch (e) {} }

  // cardedge.py asks again when the theme has changed: Anki's classes for it reach the page in the same round of scripts
  window.kcCardLook = function () { window.kcCardBg = ""; setTimeout(check, 60); };

  // after each question, as the last step in Anki's own queue of page updates: the card's HTML, its classes and MathJax are in
  // place then
  var show = window._showQuestion, queue = window._queueAction;
  if (typeof show === "function" && typeof queue === "function") {
    window._showQuestion = function () {
      var r = show.apply(this, arguments);
      queue(check);
      return r;
    };
    return;
  }
  // without Anki's queue (another version of its page), a moment after the card's HTML changes
  var qa = document.getElementById("qa"), timer = null;
  if (qa) {
    new MutationObserver(function () {
      clearTimeout(timer);
      timer = setTimeout(check, 60);
    }).observe(qa, { childList: true });
  }
})();
