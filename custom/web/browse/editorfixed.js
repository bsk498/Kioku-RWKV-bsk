// An editor's page keeps the screen's width (editorfixed.py).
(function () {
  var m = document.querySelector('meta[name="viewport"]'), z = window.__kiokuZoom || 1;
  if (!m) { m = document.createElement("meta"); m.name = "viewport"; document.head.appendChild(m); }
  // (what Kioku's webscripts.ZOOM_JS starts from, for 100%)
  m.setAttribute("data-kioku-viewport",
    "width=device-width, initial-scale=1, minimum-scale=1, maximum-scale=1, user-scalable=no");
  m.content = (z === 1 ? "width=device-width, " : "") + "initial-scale=" + z + ", minimum-scale=" + z +
    ", maximum-scale=" + z + ", user-scalable=no";
  if (document.getElementById("kc-fixed")) { return; }
  var s = document.createElement("style");
  s.id = "kc-fixed";
  s.textContent = __CSS__;
  document.head.appendChild(s);
})();
