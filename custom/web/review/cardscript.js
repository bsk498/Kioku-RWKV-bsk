(function () {
  if (window.kcRead || !document.getElementById("study")) { return; }
  var ends = ["touchstart", "pointerdown", "pagehide"], wait, frame;
  function end() {
    clearTimeout(wait);
    if (frame) { frame.remove(); }
    ends.forEach(function (e) { removeEventListener(e, end, true); });
    delete window.kcRead;
  }
  window.kcRead = end;
  ends.forEach(function (e) { addEventListener(e, end, {capture: true, passive: true}); });
  function read(src) {
    if (window.kcRead !== end) { return; }
    if (!src) { return end(); }
    frame = document.createElement("iframe");
    frame.style.display = "none";
    document.documentElement.appendChild(frame);
    var page = frame.contentDocument, script = page.createElement("script");
    script.onload = script.onerror = end;
    script.src = src;
    page.head.appendChild(script);
  }
  requestAnimationFrame(function () {
    if (window.kcRead === end) { wait = setTimeout(function () { pycmd("kcread", read); }, 400); }
  });
})();
