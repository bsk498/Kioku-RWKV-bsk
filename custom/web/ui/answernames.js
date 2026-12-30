// The answer buttons for VoiceOver (ui/a11y.py): their names and intervals, each time the bar is drawn anew.
(function () {
  var middle = document.getElementById("middle"), names = __NAMES__;
  if (!middle || !window.MutationObserver) { return; }
  new MutationObserver(function () {
    middle.querySelectorAll("button[data-ease]").forEach(function (b) {
      var ivl = b.querySelector(".nobold"), label = names[b.dataset.ease] || b.textContent.trim();
      var said = label + (ivl && ivl.textContent.trim() ? ", " + ivl.textContent.trim() : "");
      if (b.getAttribute("aria-label") !== said) { b.setAttribute("aria-label", said); }
      b.removeAttribute("title");
    });
  }).observe(middle, {childList: true});
})();
