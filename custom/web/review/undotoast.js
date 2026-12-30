// The capsule after an answer (undotoast.py): what was graded, and Undo
(function () {
  var hideTimer = null;
  function el() {
    var t = document.getElementById("kc-undo");
    if (!t) {
      t = document.createElement("div");
      t.id = "kc-undo";
      t.setAttribute("role", "status");
      t.innerHTML = '<span class="kc-dot"></span><span class="kc-name"></span><span class="kc-ivl"></span>' +
                    '<button type="button">Undo</button>';
      t.querySelector("button").addEventListener("click", function (e) {
        e.preventDefault(); e.stopPropagation();
        window.kcUndoHide();
        pycmd("kc-undo");
      });
      document.body.appendChild(t);
    }
    return t;
  }
  // above another add-on's panel fixed at the bottom of the card, if one is in the way
  function clear(t) {
    t.style.bottom = "14px";
    var me = t.getBoundingClientRect(), lift = 0;
    var kids = document.body.children;
    for (var i = 0; i < kids.length; i++) {
      var k = kids[i];
      if (k === t || k.id === "qa") { continue; }
      var cs = getComputedStyle(k);
      if (cs.position !== "fixed" || cs.display === "none" || cs.visibility === "hidden") { continue; }
      var r = k.getBoundingClientRect();
      if (r.width && r.height && r.left < me.right && r.right > me.left && r.bottom > me.top - 4 &&
          r.top < window.innerHeight && r.top > window.innerHeight / 2) {
        lift = Math.max(lift, window.innerHeight - r.top + 8);
      }
    }
    if (lift) { t.style.bottom = lift + "px"; }
    // where it sits, for Kioku's capsule messages on this screen: the one after an Undo shows in its place
    var line = lift || 14;
    if (window.kcUndoLine !== line) { window.kcUndoLine = line; pycmd("kc-undo-line:" + line); }
  }
  window.kcUndoToast = function (info) {
    var t = el();
    t.querySelector(".kc-dot").style.background = info.color || "#8e8e93";
    t.querySelector(".kc-name").textContent = info.name || "";
    t.querySelector(".kc-ivl").textContent = info.ivl || "";
    t.querySelector("button").textContent = info.undo || "Undo";
    clear(t);
    t.classList.add("kc-on");
    if (hideTimer) { clearTimeout(hideTimer); }
    hideTimer = setTimeout(window.kcUndoHide, info.ms || 3500);
  };
  window.kcUndoHide = function () {
    var t = document.getElementById("kc-undo");
    if (t) { t.classList.remove("kc-on"); }
    if (hideTimer) { clearTimeout(hideTimer); hideTimer = null; }
  };
})();
