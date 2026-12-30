// Whether this page runs on behind the bars, and how far past the room between them (floating.py): told in points, wanted in
// the page's own px.
(function (r) {
  function f() {
    var k = (window.innerWidth || 0) / __WIDTH__ || 1;
    if (k < .5 || k > 4) { k = 1; }
    r.style.setProperty("--kc-out-t", __ABOVE__ * k + "px");
    r.style.setProperty("--kc-out-b", __BELOW__ * k + "px");
  }
  r.classList.toggle("kc-float", __ON__);
  r.classList.toggle("kc-home", __HOME__);
  f();
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", f); }
})(document.documentElement);
