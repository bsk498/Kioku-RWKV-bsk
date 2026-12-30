// kcLeave: the page is about to be replaced and fades out from the tap; the next page never waits for it. What is fixed to its
// foot stays where it is while the answer bar opens or closes under it. kcBack: it stays after all (inplace.py), or no page came.
(function () {
  if (window.kcLeave) { return; }
  var gone = null, kept = [];
  window.kcBack = function () {
    if (!gone) { return; }
    gone.cancel();
    gone = null;
    kept.splice(0).forEach(function (k) { k[0].setAttribute("style", k[1]); });
  };
  window.kcLeave = function () {
    var body = document.body;
    if (gone || !body || !body.animate || matchMedia("(prefers-reduced-motion: reduce)").matches) { return; }
    [].forEach.call(body.children, function (e) {
      var s = getComputedStyle(e);
      if (s.position !== "fixed" || s.display === "none" || s.bottom === "auto") { return; }
      kept.push([e, e.getAttribute("style") || "", s.top]);
    });
    kept.forEach(function (k) {
      k[0].style.setProperty("top", k[2], "important");
      k[0].style.setProperty("bottom", "auto", "important");
    });
    gone = body.animate([{opacity: 1}, {opacity: 0}], {duration: 90, easing: "ease-in", fill: "forwards"});
    setTimeout(window.kcBack, 2000);
  };
})();
