// For the scripts that watch touches on a card (gestures.js, swipegrade.js, cardhold.js): whose touch is it?
(function () {
  // a panel floating over the card (another add-on's, Remaining Time's box): anything fixed in place, or placed outside the
  // card. Touches that start on one belong to it
  window.kcFloats = function (el) {
    var qa = document.getElementById("qa"), outside = !(qa && qa.contains(el));
    for (; el && el.nodeType === 1 && el !== document.body && el !== document.documentElement; el = el.parentElement) {
      var p = getComputedStyle(el).position;
      if (p === "fixed" || p === "sticky" || (outside && p === "absolute")) { return true; }
    }
    return false;
  };
  // a part of the card that a sideways finger scrolls (a wide table)
  window.kcSideways = function (el) {
    for (; el && el !== document.body; el = el.parentElement) {
      if (el.scrollWidth > el.clientWidth + 2 && /^(auto|scroll)$/.test(getComputedStyle(el).overflowX)) { return true; }
    }
    return false;
  };
})();
