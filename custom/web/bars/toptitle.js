// The two names in the middle of the top bar (tabbar.py): the page's, and the profile's until that one comes.
(function () {
  var root = document.documentElement;
  function box(id, t) {
    var n = document.getElementById(id);
    if (!n && document.body) {
      n = document.createElement("div"); n.id = id; n.appendChild(document.createElement("span"));
      document.body.appendChild(n);
    }
    if (n && n.firstChild.textContent !== t) { n.firstChild.textContent = t; }
    return n;
  }
  // the names' room: all there is between the two trays, and as high as the bar's own row. In the bar's middle; one too long for
  // that moves off it, only as far as it has to. (topfit.js asks too: a tray has another size, the readout's with each figure)
  window.kcMiddle = function () {
    var n = document.getElementById("kc-name"), w = document.getElementById("kc-who"); if (!n || !w) { return; }
    var h = document.querySelector(".header"), b = h && h.getBoundingClientRect();
    var l = document.querySelector(".left-tray"), r = document.querySelector(".right-tray");
    var from = (l ? l.getBoundingClientRect().right : 0) + 8;
    var to = (r && r.childElementCount ? r.getBoundingClientRect().left : innerWidth) - 8, room = Math.max(0, to - from);
    [n, w].forEach(function (e) {
      e.style.maxWidth = (e === w && room < 40 ? 0 : room) + "px";
      if (b && b.height) { e.style.top = b.top + "px"; e.style.height = b.height + "px"; }
      var wide = e.getBoundingClientRect().width, key = innerWidth + e.textContent, x = e.kcAt && e.kcAt[0] === key ? e.kcAt[1] : NaN;
      // (where it was, if it still can be: the readout has another width every few seconds)
      if (!(x >= from && x + wide <= to)) { x = Math.max(from, Math.min((innerWidth - wide) / 2, to - wide)); }
      e.kcAt = [key, x];
      e.style.left = (x + wide / 2) + "px";
    });
  };
  // b: on a screen with the tab bar; t: its name; g: the large title has scrolled away; p: the profile's name
  window.kcBar = function (b, t, g, p) {
    if (!box("kc-name", t) || !box("kc-who", p || "")) { return; }
    var was = root.classList.contains("kc-nb");
    root.classList.toggle("kc-nb", !!b);
    if (b && (g || p)) { window.kcMiddle(); }
    root.classList.toggle("kc-named", !!(b && g));
    if (was !== !!b && window.kcFitTop) { window.kcFitTop(); }
  };
  function start() { window.kcBar.apply(null, __NOW__); }
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", start); } else { start(); }
})();
