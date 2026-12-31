// The capsule after an answer (undotoast.py): what was graded, Edit and Undo. `plain`: what Anki says of a card
// suspended, buried or deleted, and Undo alone
(function () {
  var hideTimer = null, stays = 3500;
  function button(t, name, message) {
    t.querySelector(name).addEventListener("click", function (e) {
      e.preventDefault();
      window.kcUndoHide();
      pycmd(message);
    });
  }
  function count() {
    if (hideTimer) { clearTimeout(hideTimer); }
    hideTimer = setTimeout(window.kcUndoHide, stays);
  }
  function el() {
    var t = document.getElementById("kc-undo");
    if (!t) {
      t = document.createElement("div");
      t.id = "kc-undo";
      t.setAttribute("role", "status");
      t.innerHTML = '<span class="kc-dot"></span><span class="kc-name"></span><span class="kc-ivl"></span>' +
                    '<button type="button" class="kc-edit" aria-label="Edit Previous Card"></button>' +
                    '<button type="button" class="kc-undo"></button>';
      button(t, ".kc-edit", "kc-undo:edit");
      button(t, ".kc-undo", "kc-undo");
      // none of its taps is one on the card; while a finger is on it, it stays
      t.addEventListener("click", function (e) { e.stopPropagation(); });
      t.addEventListener("touchstart", function () { clearTimeout(hideTimer); }, {passive: true});
      ["touchend", "touchcancel"].forEach(function (up) { t.addEventListener(up, count, {passive: true}); });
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
  // (rtbox.js: Remaining Time's box came or moved, and a message may come before the first capsule)
  window.kcUndoClear = function () { clear(el()); };
  window.kcUndoToast = function (info) {
    var t = el();
    t.classList.toggle("kc-plain", !!info.plain);
    t.querySelector(".kc-dot").style.background = info.color || "#8e8e93";
    t.querySelector(".kc-name").textContent = info.name || "";
    t.querySelector(".kc-ivl").textContent = info.ivl || "";
    t.querySelector(".kc-edit").textContent = info.edit || "Edit";
    t.querySelector(".kc-undo").textContent = info.undo || "Undo";
    clear(t);
    t.classList.add("kc-on");
    stays = info.ms || stays;
    count();
  };
  window.kcUndoHide = function () {
    var t = document.getElementById("kc-undo");
    if (t) { t.classList.remove("kc-on"); }
    if (hideTimer) { clearTimeout(hideTimer); hideTimer = null; }
  };
})();
