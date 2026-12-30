// In the head of a review's page: it comes in one piece with its first card (motion.js calls kcCome), at the latest after 1.5 s.
(function (r, was) {
  r.classList.add("kc-coming");
  if (was) { r.style.setProperty("--kc-was", was); }
  window.kcCome = function () {
    if (!r.classList.contains("kc-coming")) { return; }
    r.classList.remove("kc-coming");
    if (document.body.animate && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
      document.body.animate([{opacity: __FROM__}, {opacity: 1}], {duration: __MS__, easing: "ease-out"});
    }
  };
  setTimeout(window.kcCome, 1500);
})(document.documentElement, __WAS__);
