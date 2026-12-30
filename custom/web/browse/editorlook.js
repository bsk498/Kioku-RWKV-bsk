// How an editor's page is seen: [its scale beside what it should be, points across, its own width, from where, the field
// with the cursor and its text size] (editorfixed.py asks).
(function () {
  var v = window.visualViewport, a = document.activeElement;
  while (a && a.shadowRoot && a.shadowRoot.activeElement) { a = a.shadowRoot.activeElement; }
  return v ? [v.scale / (window.__kiokuZoom || 1), v.width, document.documentElement.clientWidth, v.offsetLeft,
    a ? a.localName + " " + getComputedStyle(a).fontSize : "none"] : null;
})()
