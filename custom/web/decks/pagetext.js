// The text's size in a page that is open already (pagetext.py).
(function (css) {
  var s = document.getElementById("kc-text");
  if (!s) {
    s = document.createElement("style");
    s.id = "kc-text";
    document.head.appendChild(s);
  }
  s.textContent = css;
  if (window.kcNames) { window.kcNames(true); }  // (longnames.js: how much of a deck's name a line holds)
})(__CSS__);
