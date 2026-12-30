// Another note: from its top, and every field from its left (browseeditor.py).
(function () {
  var box = document.querySelector(".note-editor");
  if (box) { box.scrollTop = 0; }
  document.querySelectorAll(".editor-field").forEach(function (f) { f.scrollLeft = 0; });
})();
