// The text's size in a page that is open already (pagetext.py).
(function (css) {
  var s = document.getElementById("kc-text");
  if (!s) {
    s = document.createElement("style");
    s.id = "kc-text";
    document.head.appendChild(s);
  }
  s.textContent = css;
})(__CSS__);
