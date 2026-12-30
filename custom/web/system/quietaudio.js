// a page's own sounds: <audio> and <video> tags in a template, and scripts that play them
(function () {
  if (!window.HTMLMediaElement) { return; }
  HTMLMediaElement.prototype.play = function () { return Promise.resolve(); };
  document.addEventListener("play", function (e) { e.target.pause(); }, true);
  Object.defineProperty(HTMLMediaElement.prototype, "autoplay", {get: function () { return false; }, set: function () {}});
})();
