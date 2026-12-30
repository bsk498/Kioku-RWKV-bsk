// Where the tapped row was (page_tap.js), kept by the web view's session for the next page, so no message to Python.
(function () {
  try {
    var y = sessionStorage.getItem("kcFrom");
    if (y) { document.documentElement.style.setProperty("--kc-from", y + "px"); sessionStorage.removeItem("kcFrom"); }
  } catch (e) {}
})();
