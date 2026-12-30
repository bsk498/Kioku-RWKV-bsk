// The deck list's rows (pagelook.py): counts that change without the table being laid out again for each, the chevrons, and a
// tap anywhere on a row.
(function () {
  // Anki writes every deck's counts again each time RWKV has worked one more out. A count that is what it was stays as it is:
  // each one written, changed or not, has the whole table laid out again. Nor does "…" take a number's place: until RWKV has a
  // deck's new count its last one stays, with what is beside it (kept: the decks where that is so).
  var words = Object.getOwnPropertyDescriptor(Node.prototype, "textContent"), kept = {};
  var named = Object.getOwnPropertyDescriptor(Element.prototype, "className");
  if (words && words.set && named && named.set) {
    Object.defineProperty(HTMLSpanElement.prototype, "textContent", {configurable: true, enumerable: true,
      get: function () { return words.get.call(this); },
      set: function (v) {
        var id = this.id, t = this.firstChild;
        if (id.slice(0, 5) === "deck-") {
          var deck = id.split("-")[1];
          if (id.slice(-13) === "-review-count") {
            kept[deck] = v === "…" && /[0-9]/.test(words.get.call(this));
            if (kept[deck]) { return; }
          }
          if (kept[deck] && id.slice(-13) === "-review-limit") { return; }
          if (t ? !t.nextSibling && t.nodeType === 3 && t.data === String(v) : v === "") { return; }
        }
        words.set.call(this, v);
      }});
    Object.defineProperty(HTMLSpanElement.prototype, "className", {configurable: true, enumerable: true,
      get: function () { return named.get.call(this); },
      set: function (v) {
        var id = this.id;
        if (id.slice(0, 5) === "deck-" && (named.get.call(this) === v
            || kept[id.split("-")[1]] && id.slice(-13) === "-review-count")) { return; }
        named.set.call(this, v);
      }});
  }
  function mark() {
    var links = document.querySelectorAll("a.collapse");
    for (var i = 0; i < links.length; i++) {
      // Anki writes + for a closed deck and − (U+2212) for an open one
      var open = links[i].textContent.trim() !== "+";
      links[i].classList.toggle("kc-open", open);
      links[i].setAttribute("aria-label", open ? "Close" : "Open");
    }
  }
  // (inplace.js, for rows that are put in later)
  window.kcMark = mark;
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", mark); } else { mark(); }
  // a tap anywhere on a row (its counts, the space after the name) opens the deck, as a tap on its name does; the chevron and ⋯
  // keep their own jobs
  document.addEventListener("click", function (e) {
    if (e.shiftKey || e.defaultPrevented) { return; }
    var row = e.target.closest && e.target.closest("tr.deck");
    if (!row || e.target.closest("a, .opts, .collapse")) { return; }
    var link = row.querySelector("a.deck");
    if (link) { link.click(); }
  });
})();
