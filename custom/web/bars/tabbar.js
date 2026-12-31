// The tab bar's part in the deck list's and a deck's page (tabbar.py): taps, Sync's state (kcTabs), the capsule small or large as
// the page is scrolled, and word to Python when the large title goes out of view or comes back.
(function () {
  if (window.kcTabs) { return; }
  var root = document.documentElement, c = __CONFIG__, nav, last = 0, run = 0, mini = false;
  c.now = window.kcNow || c.now;
  function el() { return document.scrollingElement || document.body; }
  window.kcTabs = function (s) {
    var a = nav && nav.querySelector('[data-tab="sync"]');
    if (!a) { return; }
    a.classList.toggle("kc-wait", s.sync > 0);
    a.classList.toggle("kc-full", s.sync === 2);
    a.classList.toggle("kc-spin", !!s.spin);
  };
  function scrolled() {
    var e = el(), y = e.scrollTop, d = y - last, end = e.scrollHeight - e.clientHeight;
    last = y;
    if (y < 0 || y > end || y > 16 && y === window.kcAt) { return; }  // (the rubber band at either end; put there by place.js)
    run = (d > 0) === (run > 0) ? run + d : d;
    var now = y < 16 || run < -20 ? false : run > 20 ? true : mini;
    if (now !== mini) { mini = now; root.classList.toggle("kc-mini", now); }
  }
  function start() {
    nav = document.getElementById("kc-tabs");
    if (!nav) {
      document.body.insertAdjacentHTML("beforeend", c.html);
      nav = document.getElementById("kc-tabs");
    }
    window.kcTabs(c.now);
    nav.addEventListener("click", function (e) {
      var a = e.target.closest("a[data-tab]");
      e.preventDefault(); e.stopPropagation();
      if (!a) { return; }
      // Decks, tapped on the scrolled deck list: to its top, as iOS's tab bars do
      if (a.hasAttribute("aria-current") && c.list && el().scrollTop > 40) {
        window.scrollTo({top: 0, behavior: "smooth"});
        return;
      }
      pycmd("kcnb:tab:" + a.getAttribute("data-tab"));
    });
    var title = document.getElementById("kc-large") || document.querySelector("center > h3, .congrats h1");
    last = window.kcAt || 0;  // (place.js: a page that opens where it was hasn't been scrolled)
    if (title && window.IntersectionObserver) {
      var gone = !!window.kcGone;  // (what Python takes it to be)
      new IntersectionObserver(function (seen) {
        var now = !seen[seen.length - 1].isIntersecting;
        if (now !== gone) { gone = now; pycmd("kcnb:title:" + (now ? 1 : 0)); }
      }, {rootMargin: "-14px 0px 0px 0px"}).observe(title);
    }
    document.addEventListener("scroll", scrolled, {passive: true});
  }
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", start); } else { start(); }
})();
