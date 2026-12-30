// A deck's row that is held (pagelook.py): its menu opens, as at the ⋯ at the row's end. With DRAG the row can also be carried
// to another deck (kcDeckDrag, deckmenu.js): the menu opens when the finger stays. Its touch listeners are also what WebKit
// needs to show :active, the rows' shade.
(function () {
  var timer = null, start = null, fired = false, drag = __DRAG__, held = null, carry = false;
  function cancel() { if (timer) { clearTimeout(timer); timer = null; } }
  function open(row) { timer = null; fired = true; pycmd(__HOLD__ + row.id); }
  document.addEventListener("touchstart", function (e) {
    if (carry) { window.kcDeckDrag("cancel"); }
    cancel(); fired = false; held = null; carry = false; window.kcHeld = false;
    var row = e.target.closest && e.target.closest("tr.deck");
    if (!row || e.touches.length !== 1 || e.target.closest(".opts, .collapse")) { return; }
    start = [e.touches[0].clientX, e.touches[0].clientY];
    timer = setTimeout(function () {
      row.classList.add("kc-held");
      setTimeout(function () { row.classList.remove("kc-held"); }, 350);
      if (!drag) { open(row); return; }
      held = row; window.kcHeld = true;
      pycmd("kcdk:lift");
      timer = setTimeout(function () { open(row); }, 160);
    }, drag ? 320 : 480);
  }, {passive: true});
  document.addEventListener("touchmove", function (e) {
    if (held) {
      var x = e.touches[0].clientX, y = e.touches[0].clientY;
      if (e.cancelable) { e.preventDefault(); }
      if (!carry && Math.abs(x - start[0]) + Math.abs(y - start[1]) > 12 && window.kcDeckDrag) {
        cancel(); fired = carry = true; window.kcDeckDrag("begin", held);
      }
      if (carry) { window.kcDeckDrag("move", x, y); }
      return;
    }
    if (timer && start && (Math.abs(e.touches[0].clientX - start[0]) > 10 || Math.abs(e.touches[0].clientY - start[1]) > 10)) {
      cancel();
    }
  }, {passive: !drag});
  function lift(how) {
    cancel();
    if (carry) { window.kcDeckDrag(how); }
    held = null; carry = false; window.kcHeld = false;
  }
  // (let go before the menu opened and without a move, it is a slow tap: the click opens the deck)
  document.addEventListener("touchend", function () { lift("drop"); }, {passive: true});
  document.addEventListener("touchcancel", function () { lift("cancel"); }, {passive: true});
  // the lift after a hold doesn't also open the deck
  document.addEventListener("click", function (e) {
    if (fired) { fired = false; e.preventDefault(); e.stopPropagation(); }
  }, true);
})();
