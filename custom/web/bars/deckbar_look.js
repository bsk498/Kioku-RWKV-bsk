// What the deck list's or overview's bar page holds, for deckbar.py's look at it: how many buttons, how many have a size, how many
// are in view, the page's height, the view's, why none has a size, whether the page is closed, the page's width.
(function(){
  var d = document, all = d.querySelectorAll('button'), sized = 0, shown = 0, why = '';
  for (var i = 0; i < all.length; i++) {
    var r = all[i].getBoundingClientRect();
    if (r.width > 4 && r.height > 4) { sized++; if (r.bottom <= window.innerHeight + 1) { shown++; } }
  }
  if (all.length && !sized) {
    for (var e = all[0]; e && e.nodeType === 1; e = e.parentElement) {
      var c = getComputedStyle(e);
      if (c.display === 'none' || c.visibility === 'hidden') {
        why = (c.display === 'none' ? 'display: none' : 'visibility: hidden') + ' on ' + e.tagName.toLowerCase() + (e.id ? '#' + e.id : '');
        break;
      }
    }
    if (!why) { why = 'no size'; }
  }
  return [all.length, sized, shown, d.documentElement.offsetHeight, window.innerHeight, why,
    d.documentElement.classList.contains('kc-bar-empty') ? 1 : 0, window.innerWidth || 0];
})()
