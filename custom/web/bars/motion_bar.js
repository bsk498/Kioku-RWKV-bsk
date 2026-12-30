// The bars' part of motion.py: they have no card and nothing that scrolls.
(function () {
  window.kcMotion = function (c) { document.documentElement.classList.toggle("kc-m-press", !!c.press); };
  window.kcMotion(__CONFIG__);
  document.addEventListener("touchstart", function () {}, {passive: true});
})();
