// The answer bar's page: where its parts go, its clock, its counts, its two sides, taps beside a button. It goes around
// reviewer-bottom.js's functions (showQuestion, showAnswer, updateTime, …) under their own names, so Anki's calls work
// unchanged. The page's own script has set kcAlways, kcLimit, kcPeak and kcPlace before this one (bottombar.py).
(function () {
  var tick = null;
  var origShowAnswer = showAnswer;
  var origUpdateTime = updateTime;
  var origSetCounts = setRemainingCounts;
  var root = document.documentElement;
  var timerBox = document.getElementById("kc-timer");
  var center = document.getElementById("kc-center");
  var middle = document.getElementById("middle");
  var edit = document.getElementById("kc-edit");
  var more = document.getElementById("kc-more");
  var summary = document.getElementById("timebox-summary");
  var countsBox = document.getElementById("kc-counts");

  // --- where things go ----------------------------------------------------------------------------------------------

  function zone(side, part) {
    return document.querySelector("#kc-" + side + " ." + part);
  }
  function place() {
    var P = kcPlace;
    // Edit before More in both corners: Edit at the left edge, More at the right edge when they share a corner
    [["l", "left"], ["r", "right"]].forEach(function (z) {
      var corner = zone(z[0], "kc-corner");
      var order = [edit, more];
      order.forEach(function (b) {
        var key = b === edit ? "edit" : "more";
        if (P[key] === z[1]) { corner.appendChild(b); }
      });
    });
    // The counts and the timer where they were put, for this width of page (barlayout.py); the timebox's text in the
    // middle, or on the timer's side where the bar is one row
    var w = wide.matches ? 1 : 0, cAt = P.counts[w], tAt = P.timer[w];
    var tb = P.timebox === "center" && w && root.classList.contains("kc-caps") ? tAt : P.timebox;
    // (one that is off, or in the top bar, waits out of the way: a place with nothing in it takes no room)
    var off = function (name) { return root.classList.contains("kc-hide-" + name); };
    [[summary, off("timebox") ? "away" : tb], [countsBox, off("counts") ? "away" : cAt], [timerBox, off("timer") ? "away" : tAt]]
      .forEach(function (i) { zoneOf(i[1]).appendChild(i[0]); });
    root.classList.toggle("kc-no-strip", !P.rest && (cAt === "top" || off("counts")));
    sideW = 0; balance();
  }
  var wide = window.matchMedia("(min-width: 640px)");
  function zoneOf(at) { return at === "left" ? zone("l", "kc-ztext") : at === "right" ? zone("r", "kc-ztext") :
    at === "away" || at === "top" ? document.getElementById("kc-away") : center; }
  // Centred buttons (`buttons_centered`): both sides as wide as the wider one. The browser says when a side's width
  // changed, before that frame is drawn: nothing is measured here. It only grows (a count that loses a digit doesn't move
  // the buttons), until things are placed again
  var sideW = 0, sideNow = {}, sideSet = "";
  function balance() {
    var most = Math.ceil(Math.max(sideNow["kc-l"] || 0, sideNow["kc-r"] || 0));
    sideW = Math.max(sideW, most);
    var fits = kcPlace.mid && wide.matches && root.classList.contains("kc-caps") && most > 0 && window.innerWidth - 2 * sideW > 400;
    var set = fits ? sideW + "px" : "";
    if (set === sideSet) { return; }
    sideSet = set;
    if (set) { root.style.setProperty("--kc-sidew", set); } else { root.style.removeProperty("--kc-sidew"); }
  }
  if (window.ResizeObserver) {
    var watch = new ResizeObserver(function (all) {
      all.forEach(function (e) { sideNow[e.target.id] = e.contentRect.width; });
      balance();
    });
    watch.observe(document.getElementById("kc-l")); watch.observe(document.getElementById("kc-r"));
  }
  wide.addEventListener("change", function () { place(); });

  // Anki writes each answer button's label as bare text: wrapped, so it can be trimmed to its letters' height like the
  // interval above it. Another add-on may have put the label in its own element: whatever in the button isn't the
  // interval is the label
  function wrapLabels() {
    var buttons = middle.querySelectorAll("button[data-ease]");
    for (var i = 0; i < buttons.length; i++) {
      var b = buttons[i];
      if (b.querySelector(":scope > .kc-lab")) { continue; }
      var parts = [];
      for (var j = 0; j < b.childNodes.length; j++) {
        var n = b.childNodes[j];
        if (n.nodeType === 1 && n.classList.contains("nobold")) { continue; }
        if (n.nodeType === 3 && !n.textContent.trim()) { continue; }
        if (n.nodeType === 1 && n.tagName === "BR") { continue; }
        parts.push(n);
      }
      if (!parts.length) { continue; }
      var span = document.createElement("span");
      span.className = "kc-lab";
      b.insertBefore(span, parts[0]);
      parts.forEach(function (n) { span.appendChild(n); });
    }
  }
  // the whole question row shows the answer
  middle.addEventListener("click", function (e) {
    if (!root.classList.contains("kc-q") || e.target.closest("#ansbut")) { return; }
    pycmd("ans");
  });
  var shownTime = null;
  // (before a side has been shown, nothing ticks)
  var started = false;

  window.kcApply = function (s) {
    for (var k in s.vars) { root.style.setProperty(k, s.vars[k]); }
    for (var c in s.classes) { root.classList.toggle(c, s.classes[c]); }
    kcAlways = s.always;
    if (s.place) { kcPlace = s.place; place(); }
    // the timer or the timebox shown or hidden just now: the tick follows at once
    if (started && (tick !== null) !== needTick()) { schedule(); }
  };

  // --- the clock ----------------------------------------------------------------------------------------------------

  // A second's tick only while something on the screen counts: the card's timer until its limit, a timebox with its text
  // or its line shown. The next question sets both afresh
  function needTick() {
    var timerRuns = maxTime > 0 && !timerStopped && time < maxTime &&
      !root.classList.contains("kc-hide-timer");
    var boxShows = timeboxLimit !== 0 &&
      !(root.classList.contains("kc-hide-timebox") && root.classList.contains("kc-no-tbline"));
    return timerRuns || boxShows;
  }
  function step() {
    if (timeboxLimit !== 0) { timeboxElapsed += 1; updateTimeboxProgress(); }
    if (!timerStopped && !reviewerTransitionActive) { time += 1; updateTime(); }
    if (!needTick()) { schedule(); }
  }
  function schedule() {
    if (tick !== null) { clearInterval(tick); tick = null; }
    if (typeof intervalId !== "undefined" && intervalId !== undefined) {
      clearInterval(intervalId); intervalId = undefined;
    }
    if (!resting && !document.hidden && needTick()) { tick = setInterval(step, 1000); }
  }
  // The review is over and nothing draws over this page (topbar.draw_bar): no clock any more, also not back from another app
  var resting = false;
  window.kcRest = function () {
    resting = true;
    schedule();
  };

  // --- the counts ---------------------------------------------------------------------------------------------------

  function copyCounts() {
    var src = document.querySelector("#ansbut .stattxt");
    var dst = document.getElementById("kc-counts");
    if (src && dst && dst.innerHTML !== src.innerHTML) { dst.innerHTML = src.innerHTML; }
    if (src && src.textContent.trim()) { progress(src); }
  }

  // Session progress: done of what was due at the most this review, also before this page was made; counted only while the
  // line shows
  var peak = kcPeak, fill = document.querySelector("#kc-prog i"), shownPart = -1;
  function progress(src) {
    if (!fill || !root.classList.contains("kc-prog")) { return; }
    var left = 0, seen = false, open = false;
    ["new-count", "learn-count", "review-count"].forEach(function (c) {
      var e = src.querySelector("." + c), n = e ? parseInt(e.textContent, 10) : NaN;
      if (!isNaN(n)) { left += n; seen = true; } else if (e && e.textContent.trim()) { open = true; }
    });
    // ("…" while RWKV counts: the line waits for the number, a moment later)
    if (!seen || open) { return; }
    peak = Math.max(peak, left);
    var part = peak ? 1 - left / peak : 0;
    if (part === shownPart) { return; }
    // it glides over a step one can see: in a long session a card is 2 px, and a glide draws this page for half a second
    fill.style.transition = Math.abs(part - shownPart) * fill.parentNode.clientWidth < 4 ? "none" : "";
    shownPart = part;
    fill.style.transform = "translateX(" + (100 * part - 100).toFixed(2) + "%)";
  }

  // --- Anki's own functions, with the kit's part --------------------------------------------------------------------

  // the page only changes when the shown text does
  updateTime = function () {
    var key = maxTime === 0 ? "" : Math.min(maxTime, time) + "/" + maxTime;
    if (key === shownTime) { return; }
    shownTime = key;
    origUpdateTime();
    var off = maxTime === 0;
    if (timerBox && timerBox.hidden !== off) { timerBox.hidden = off; }
  };
  showAnswer = function (html, stopTimer) {
    started = true;
    origShowAnswer(html, stopTimer);
    root.classList.remove("kc-q");
    wrapLabels();
    schedule();
  };
  // (the question side the page came with, firstcard.py: sent again, it is left as it is)
  var came = null;
  // a page made in the middle of a card (the bar drawn afresh): its first question goes on from the time it came with
  var sofar = time;
  function question(html, limit) {
    if (html === came) { timerStopped = false; } else { origShowAnswer(html); }
    came = null;
    root.classList.add("kc-q");
    time = sofar; sofar = 0;
    maxTime = limit > 0 ? limit : (kcAlways ? kcLimit : 0);
    updateTime();
    copyCounts();
  }
  showQuestion = function (html, limit) {
    started = true;
    question(html, limit);
    schedule();
  };
  window.kcFirst = function (html, limit) { question(html, limit); came = html; };
  setRemainingCounts = function () {
    came = null;
    origSetCounts.apply(null, arguments);
    copyCounts();
  };
  // RWKV's counts, come while the answer is up (topcounts.py): there is no .stattxt then
  window.kcCounts = function (html) {
    if (countsBox) { countsBox.innerHTML = html; progress(countsBox); }
  };
  // the bar shrinks with a transform (no layout), and the text is written only when it changes
  updateTimeboxProgress = function () {
    var bar = document.getElementById("timebox-progress");
    var fill = bar && bar.firstElementChild;
    var n = document.getElementById("timebox-summary");
    if (!bar || !fill || !n) { return; }
    var off = timeboxLimit === 0;
    if (bar.hidden !== off) { bar.hidden = off; }
    var text = "", scale = "scaleX(0)";
    if (!off) {
      var left = Math.max(timeboxLimit - timeboxElapsed, 0);
      var avg = timeboxReps > 0 && timeboxElapsed > 0
        ? " · " + Math.round(timeboxElapsed / timeboxReps) + "s" : "";
      text = formatTime(left) + " · " + timeboxReps + avg;
      scale = "scaleX(" + (left / timeboxLimit).toFixed(3) + ")";
    }
    if (fill.style.transform !== scale) { fill.style.transform = scale; }
    if (n.textContent !== text) { n.textContent = text; }
  };
  document.addEventListener("visibilitychange", schedule);
  // (a side drawn with its card, together.js, counts from when the card is up)
  window.kcClock = schedule;
  place();

  // --- wide taps (`wide_taps`) --------------------------------------------------------------------------------------

  // A tap between the buttons, under them (the space above the home indicator) or on the row's empty parts goes to the
  // nearest button in that column, within 24 px. Buttons, links and the strip's icons keep their own taps
  document.addEventListener("click", function (e) {
    if (!root.classList.contains("kc-wide") || !middle || middle.inert) { return; }
    var t = e.target;
    if (t && t.closest && t.closest("button, a, input, select, textarea, label, [onclick]")) { return; }
    var row = middle.getBoundingClientRect();
    if (e.clientY < row.top - 2) { return; }
    var best = null, dist = 1e9;
    Array.prototype.forEach.call(middle.querySelectorAll("button"), function (b) {
      if (b.offsetParent === null) { return; }
      var r = b.getBoundingClientRect();
      if (!r.width) { return; }
      var dx = e.clientX < r.left ? r.left - e.clientX : (e.clientX > r.right ? e.clientX - r.right : 0);
      if (dx < dist) { dist = dx; best = b; }
    });
    if (best && dist <= 24) { e.preventDefault(); e.stopPropagation(); best.click(); }
  }, true);
})();
