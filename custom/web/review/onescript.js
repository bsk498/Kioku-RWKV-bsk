// The card's page and its messages to Python. kcTell(quiet, tell) comes with each side of a card: quiet, nobody waits for
// updateToolbar and repaintNeeded, and they aren't sent; tell, the side Python wants to hear of ("kc-in:…") once it's in the
// page, after MathJax has set it, if the page has MathJax.
(function () {
  var quiet = 0, tell = "";
  window.kcTell = function (q, t) {
    quiet = q; tell = t;
    var send = window.bridgeCommand;
    if (!send || send.kcTell) { return; }
    var f = function (cmd, done) {
      if (cmd === "updateToolbar" && tell) {
        var side = "kc-in:" + tell;
        tell = "";
        if (window.MathJax) { setTimeout(function () { send(side); }, 0); } else { send(side); }
      }
      if (quiet && (cmd === "updateToolbar" || cmd === "repaintNeeded")) { return; }
      return send(cmd, done);
    };
    f.kcTell = true;
    window.bridgeCommand = f;
  };
})();
