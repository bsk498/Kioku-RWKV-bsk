// Browse's editor on a phone scrolls as one, and the line that is typed in stays in sight (browseeditor.py).
(function () {
  if (window.kcReveal) { return; }
  var css = document.createElement("style");
  css.textContent = __CSS__;
  document.head.appendChild(css);
  function caret() {
    var a = document.activeElement;
    while (a && a.shadowRoot && a.shadowRoot.activeElement) { a = a.shadowRoot.activeElement; }
    if (!a || a === document.body) { return null; }
    var root = a.getRootNode(), s = root.getSelection ? root.getSelection() : window.getSelection(), r = null;
    if (s && s.rangeCount && a.contains(s.focusNode)) { r = s.getRangeAt(0).getClientRects()[0]; }
    if (r && r.height) { return r; }
    if (s && s.focusNode && a.contains(s.focusNode)) {
      // (a cursor on an empty line or beside a picture has no box of its own: that of what it is at, or comes after)
      var kids = s.focusNode.childNodes, at = kids[s.focusOffset], near = document.createRange(), all;
      var by = at || kids[s.focusOffset - 1] || (s.focusNode !== a ? s.focusNode : null);
      if (by) {
        if (by.getBoundingClientRect) {
          all = [by.getBoundingClientRect()];
        } else {
          near.selectNodeContents(by);
          all = near.getClientRects();
        }
        r = at ? all[0] : all[all.length - 1];
        if (r && r.height) { return r; }
      }
      if (a.isContentEditable && a.firstChild) { return null; }
    }
    r = a.getBoundingClientRect();
    return r.height ? { top: r.top, bottom: Math.min(r.bottom, r.top + 40) } : null;
  }
  // the line that is typed in stays in sight when the room changes
  window.kcReveal = function () {
    var box = document.querySelector(".note-editor"), r = caret();
    if (!box || !r) { return; }
    var bar = box.querySelector(".editor-toolbar"), top = 6;
    if (bar && getComputedStyle(bar).position === "sticky") { top += bar.getBoundingClientRect().height; }
    var low = r.bottom - (innerHeight - 10), high = r.top - top;
    if (high < 0) { box.scrollTop += high; } else if (low > 0) { box.scrollTop += Math.min(low, high); }
  };
  window.addEventListener("resize", function () { requestAnimationFrame(window.kcReveal); });
  // a line that is typed in comes below the toolbar, which has two rows or three (it may not be there yet)
  function measure(tries) {
    var box = document.querySelector(".note-editor"), bar = box && box.querySelector(".editor-toolbar");
    if (!bar) { if (tries) { setTimeout(function () { measure(tries - 1); }, 250); } return; }
    new ResizeObserver(function () { box.style.setProperty("--kc-bar", bar.offsetHeight + 6 + "px"); }).observe(bar);
  }
  measure(40);
})();
