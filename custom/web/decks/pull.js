
(function () {
  var READY = 80, start = null, pulled = 0, busy = false, tag = null;
  var ARROW = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" ' +
              'stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v15M6 13l6 6 6-6"/></svg>';
  var SPIN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" ' +
             'stroke-linecap="round"><path d="M12 3a9 9 0 1 0 9 9"/></svg>';
  function el() {
    if (!tag) {
      tag = document.createElement("div");
      tag.id = "kc-pull";
      document.body.appendChild(tag);
    }
    return tag;
  }
  function show(dist) {
    var t = el(), ready = dist >= READY;
    if (!t.dataset.state || (t.dataset.state === "ready") !== ready) {
      t.innerHTML = ARROW + "<span>" + (ready ? "Release to Sync" : "Pull to Sync") + "</span>";
      t.dataset.state = ready ? "ready" : "pull";
    }
    t.classList.toggle("kc-ready", ready);
    t.style.opacity = Math.min(1, dist / READY).toFixed(2);
    t.style.transform = "translate(-50%, " + (Math.min(dist, READY + 30) * 0.6 - 40) + "px)";
  }
  function hide() { if (tag) { tag.style.opacity = "0"; tag.dataset.state = ""; } }
  document.addEventListener("touchstart", function (e) {
    // (not under a deck's sheet or menu, which is dragged down to close it, nor while a deck is searched for, which ends so)
    var over = e.target.closest && e.target.closest("#kd-over, #kd-swipe, .kc-finding");
    start = (!busy && !over && e.touches.length === 1 && (document.scrollingElement || document.body).scrollTop <= 0)
      ? e.touches[0].clientY : null;
    pulled = 0;
  }, {passive: true});
  document.addEventListener("touchmove", function (e) {
    if (window.kcHeld || window.kcAlong) { start = null; hide(); }  // (a deck being carried, a finger along the heat map's days)
    if (start === null) { return; }
    pulled = e.touches[0].clientY - start;
    if ((document.scrollingElement || document.body).scrollTop > 0 || pulled < 0) { start = null; hide(); return; }
    if (pulled > 12) { show(pulled - 12); }
  }, {passive: true});
  document.addEventListener("touchend", function () {
    if (start !== null && pulled - 12 >= READY) {
      busy = true;
      var t = el();
      t.classList.remove("kc-ready");
      t.classList.add("kc-going");
      t.innerHTML = SPIN + "<span>Syncing…</span>";
      t.style.opacity = "1";
      t.style.transform = "translate(-50%, 14px)";
      pycmd("kcsync");
      setTimeout(function () { busy = false; t.classList.remove("kc-going"); hide(); }, 1600);
    } else {
      hide();
    }
    start = null;
  }, {passive: true});
  // a touch that something else took (an alert, the edge's swipe): as if there had been none
  document.addEventListener("touchcancel", function () { start = null; if (!busy) { hide(); } }, {passive: true});
})();
