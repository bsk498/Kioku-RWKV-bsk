// A deck's page (pagelook.py): its parents' names over its own, no colons after New, Learning and To Review, zeros in grey, and
// the counts under each other where they have no room beside each other (very large text).
(function () {
  function tidy() {
    var title = document.querySelector("center > h3");
    if (title && !title.querySelector(".kc-parents")) {
      var parts = title.textContent.split("::");
      if (parts.length > 1) {
        var name = parts.pop();
        title.textContent = name;
        var up = document.createElement("span");
        up.className = "kc-parents";
        up.textContent = parts.join(" › ");
        title.insertBefore(up, title.firstChild);
      }
    }
    var cells = document.querySelectorAll("center > table table td:first-child");
    for (var i = 0; i < cells.length; i++) {
      var t = cells[i].firstChild;
      if (t && t.nodeType === 3) { t.textContent = t.textContent.replace(/[:：]\s*$/, ""); }
    }
    var counts = document.querySelectorAll("center > table table .new-count, center > table table .learn-count, " +
                                           "center > table table .review-count");
    for (var j = 0; j < counts.length; j++) { counts[j].classList.toggle("kc-zero", counts[j].textContent.trim() === "0"); }
  }
  function fit() {
    var card = document.querySelector("center > table table");
    if (!card) { return; }
    card.classList.remove("kc-rows");
    card.classList.toggle("kc-rows", [].some.call(card.querySelectorAll("td"), function (c) { return c.scrollWidth > c.clientWidth; }));
  }
  function opened() {
    tidy();
    // (told of a new size, which the title has with another width or size of text, before the frame that shows it, the first one
    // too: nothing is laid out for it. The card's own changes with what fit() does)
    var title = document.querySelector("center > h3");
    if (title && window.ResizeObserver) { new ResizeObserver(fit).observe(title); }
  }
  // (inplace.js, for counts that are put in later)
  window.kcTidy = function () { tidy(); fit(); };
  // (WebKit shows :active only on a page that listens to touches)
  document.addEventListener("touchstart", function () {}, {passive: true});
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", opened); } else { opened(); }
})();
