// A deck's page (pagelook.py): its parents' names over its own, no colons after New, Learning and To Review, zeros in grey.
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
  // (inplace.js, for counts that are put in later)
  window.kcTidy = tidy;
  // (WebKit shows :active only on a page that listens to touches)
  document.addEventListener("touchstart", function () {}, {passive: true});
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", tidy); } else { tidy(); }
})();
