// The answer bar's page when it changes with the card (together.py). The timer counts from when the card is up, as when Anki
// draws the bar then. A tap counts only for what was there when it began, and not while the bar is inert: the finger's place
// may hold another button by the time it's lifted.
(function () {
  if (!window.kcClock) { return; }
  var early = "", side = document.getElementById("ansbut") ? "question" : "", turn = 0, begun = null;
  var question = showQuestion, answer = showAnswer, inert = setReviewerTransitionActive;
  function drawn(to) {
    if (to !== side) { side = to; turn += 1; }
    early = reviewerTransitionActive ? to : "";
  }
  showQuestion = function (html, limit) { question(html, limit); drawn("question"); };
  showAnswer = function (html, stop) { answer(html, stop); drawn("answer"); };
  setReviewerTransitionActive = function (yes) {
    inert(yes);
    if (yes) { turn += 1; }
    if (yes || !early) { return; }
    if (early === "question") { time = 0; updateTime(); }
    early = "";
    kcClock();
  };
  window.addEventListener("pointerdown", function () { begun = reviewerTransitionActive ? -1 : turn; }, { capture: true, passive: true });
  window.addEventListener("click", function (e) {
    // (null: a key, or VoiceOver)
    var from = e.detail > 0 ? begun : null;
    begun = null;
    if (!reviewerTransitionActive && (from === null || from === turn)) { return; }
    if (e.target.closest && e.target.closest("a, #kc-edit, #kc-more")) { return; }
    e.preventDefault(); e.stopImmediatePropagation();
  }, true);
})();
