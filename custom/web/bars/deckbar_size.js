// The deck list's and overview's bar page says how tall it is once laid out, and again when its fonts are in (deckbar.py, _said):
// Anki measures it when the page's script first runs, which can be too early.
(function(){
  var last = -1;
  function send(){
    var d = document.documentElement;
    if (d.classList.contains('kc-bar-empty')) { return; }
    var h = d.offsetHeight;
    if (h > 0 && h !== last && window.pycmd) { last = h; pycmd('kcbarh:' + h + ':' + (window.innerWidth || 0)); }
  }
  function later(){ requestAnimationFrame(function(){ requestAnimationFrame(send); }); }
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', later); } else { later(); }
  window.addEventListener('load', later);
  if (document.fonts && document.fonts.ready) { document.fonts.ready.then(later); }
})();
