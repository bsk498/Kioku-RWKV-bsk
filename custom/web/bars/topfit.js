// The top bar's links in the room there is (topbar.py): centred on the screen when they fit, else drawn closer together, each
// step only when the one before wasn't enough:
//
// 1. the links' side padding, down to 1 px: their boxes then touch but never overlap (a link running over the next one takes
//    its taps);
// 2. the empty room inside the links (an add-on's icons with wide margins): neighbours drawn together over that room only;
// 3. the usage readout without its "CPU" word, ☰ and RWKV with less room of their own;
// 4. the whole bar's text a little smaller, down to 80 %, all at the same size;
// 5. without the controller's sign, and then as if none were connected; the time without AM or PM; the readout's figures closer together; without its third, then without its second (4 again for
//    each). Where the due counts are in the bar too, the whole readout gives way.
//
// After steps 3 to 5 the links are drawn together again only as far as still needed. Then each takes the taps halfway to its
// neighbours' text or icons (share).
//
// Measured when the bar's, a tray's or the links' size changes, not on a timer, and not again for the change a fit made itself
// (`settled`). A fit lays the bar out some twenty times, so what it set is kept by the sizes it was for (`fits`).
(function(){
var SQUEEZE_MAX = 16;  // px of a link's empty room that may be taken on either side
var pending = 0, settled = '', fits = {};
var EACH = ['margin-left', 'margin-right', 'padding-left', 'padding-right', '--kc-hl', '--kc-hr'];
function px(v){ return parseFloat(v) || 0; }
function overflow(h, t, l, r){
  var cs = getComputedStyle(h);
  var room = h.clientWidth - px(cs.paddingLeft) - px(cs.paddingRight)
    - (l ? l.offsetWidth : 0) - (r ? r.offsetWidth : 0) - 8;
  return t.scrollWidth - room;
}
function fit(bare){
  pending = 0; bare = bare === true;  // (without the controller's sign; else a frame's time)
  var h = document.querySelector('.header'); if (!h) { return; }
  var t = h.querySelector('.toolbar'); if (!t) { return; }
  var items = t.querySelectorAll('.hitem');
  if (!items.length) { return; }
  var root = document.documentElement;
  function afresh(){ put(h, items, null); root.classList.toggle('kc-nopad', bare); }
  afresh();
  var l = h.querySelector('.left-tray'), r = h.querySelector('.right-tray');
  // the links aren't shown (the deck list and a deck's page have the tab bar): nothing to fit. By their display, not their
  // width: beside two wide trays the links' column is 0 px, and that is what has to be fitted
  if (getComputedStyle(t).display === 'none') {
    h.style.removeProperty('grid-template-columns'); h.kcCentred = false;
    // (the page's name comes between the trays: three figures give it what they can without leaving one out)
    if (l && r && r.getBoundingClientRect().left - l.getBoundingClientRect().right < 86) { root.classList.add('kc-tight', 'kc-close'); }
    settled = boxes(h);
    if (window.kcMiddle) { window.kcMiddle(); }
    return;
  }
  centre(h, l, r);
  var key = [bare, h.clientWidth, l && l.offsetWidth, r && r.offsetWidth].concat(widths(items)).join(), had = fits[key];
  if (had) {
    put(h, items, had);
    if (boxes(h) === had.boxes) { settled = had.boxes; return; }
    afresh(); centre(h, l, r);
  }
  // not centred for want of a little room: the links' own padding gives it, up to 60% of what they have (past that the readout
  // beside ☰ is too wide to balance: as near as it goes)
  var need = centreNeed(h, t, l, r), give = giveable(items);
  if (need > give && document.getElementById('kc-usage')) {
    // the readout's short form ("4%", no "CPU") when that is what keeps them centred
    root.classList.add('kc-tight'); centre(h, l, r); need = centreNeed(h, t, l, r);
    if (need > give) { root.classList.remove('kc-tight'); centre(h, l, r); need = 0; }
  }
  for (var tries = 0; tries < 3 && need > 0 && need <= give; tries++) {
    // (a few passes: the links' widths round, so one pass can leave a pixel or two)
    closer(items, need + 1); centre(h, l, r);
    need = centreNeed(h, t, l, r); give = giveable(items);
  }
  var over = overflow(h, t, l, r);
  if (over > 0 && squeeze(h, t, l, r, items, over)) { fit(true); fits[key] = given(h, items); return; }
  share(items);
  settled = boxes(h);
  if (Object.keys(fits).length > 24) { fits = {}; }
  fits[key] = given(h, items);
}
function widths(items){ return Array.from(items, function(e){ return e.getBoundingClientRect().width; }); }
// what a fit has set; and that set again (null: nothing)
function given(h, items){
  var c = document.documentElement.classList;
  return {boxes: settled, text: h.style.getPropertyValue('--kc-top-text'), fit: h.style.getPropertyValue('--kc-fit'),
    cols: h.style.getPropertyValue('grid-template-columns'),
    centred: h.kcCentred, tight: c.contains('kc-tight'), noroom: c.contains('kc-noroom'),
    nopad: c.contains('kc-nopad'),
    noampm: c.contains('kc-noampm'), few: c.contains('kc-few2') ? 2 : c.contains('kc-few1') ? 1 : 0, close: c.contains('kc-close'),
    each: Array.from(items, function(e){ return EACH.map(function(p){ return e.style.getPropertyValue(p); }); })};
}
function put(h, items, g){
  var c = document.documentElement.classList;
  function set(e, p, v, must){ if (v) { e.style.setProperty(p, v, must); } else { e.style.removeProperty(p); } }
  for (var i = 0; i < items.length; i++) {
    for (var j = 0; j < EACH.length; j++) { set(items[i], EACH[j], g && g.each[i][j], j < 4 ? 'important' : ''); }
  }
  set(h, '--kc-top-text', g && g.text, ''); set(h, '--kc-fit', g && g.fit, '');
  c.toggle('kc-tight', !!g && g.tight); c.toggle('kc-noroom', !!g && g.noroom);
  c.toggle('kc-nopad', !!g && g.nopad);
  c.toggle('kc-noampm', !!g && g.noampm); c.toggle('kc-few1', !!g && g.few === 1); c.toggle('kc-few2', !!g && g.few === 2); c.toggle('kc-close', !!g && g.close);
  if (g) { set(h, 'grid-template-columns', g.cols, 'important'); h.kcCentred = g.centred; }
}
// the sizes of the boxes the ResizeObserver watches
function boxes(h){
  var out = [], els = [h, h.querySelector('.left-tray'), h.querySelector('.right-tray'), h.querySelector('.toolbar')];
  for (var i = 0; i < els.length; i++) {
    if (els[i]) { var b = els[i].getBoundingClientRect(); out.push(b.width, b.height); }
  }
  return out.join();
}
// (true: the controller's sign has to go)
function squeeze(h, t, l, r, items, over){
  var root = document.documentElement;
  over = tighten(h, t, l, r, items, over, 1);
  if (over <= 0) { return; }
  // 3. the readout's word, ☰'s and RWKV's own room
  root.classList.add('kc-tight');
  over = again(h, t, l, r, items);
  if (over <= 0) { return; }
  // 4. the bar's text, all of it
  var base = px(getComputedStyle(h).getPropertyValue('--kc-top-text')) || 14;
  function size(f){
    h.style.setProperty('--kc-top-text', (base * f).toFixed(1) + 'px'); h.style.setProperty('--kc-fit', f.toFixed(2));
    return again(h, t, l, r, items) <= 0;
  }
  function smaller(){
    if (!size(0.8)) { return false; }
    for (var f = 0.95; f > 0.81; f -= 0.05) { if (size(f)) { return true; } }
    return size(0.8);
  }
  // 5. no room at that size either: no controller's sign, no AM or PM, then the readout's figures
  var counts = document.querySelector('#kc-tcounts:not(:empty)');
  if (!counts && smaller()) { return; }
  if (!root.classList.contains('kc-nopad') && document.querySelector('#kc-pad:not([hidden])')) { return true; }
  if (document.querySelector('#kc-status:not([hidden]) .kc-ampm')) {
    root.classList.add('kc-noampm');
    if (size(1) || (!counts && smaller())) { return; }
  }
  for (var few = 1; few < 3; few++) {
    if (!document.querySelector('#kc-usage .kc-u-' + (4 - few))) { continue; }
    if (!counts) {
      root.classList.add('kc-close');
      if (size(0.8)) { return; }
      root.classList.remove('kc-close');
    }
    root.classList.remove('kc-few1'); root.classList.add('kc-few' + few);
    if (size(1) || (!counts && smaller())) { return; }
  }
  // with the due counts here too, the readout gives way
  if (counts) {
    root.classList.add('kc-noroom');
    if (size(1)) { return; }
    smaller();
  }
}
// steps 1 and 2 afresh, for what is still over
function again(h, t, l, r, items){
  for (var i = 0; i < items.length; i++) {
    var st = items[i].style;
    st.removeProperty('margin-left'); st.removeProperty('margin-right');
    st.removeProperty('padding-left'); st.removeProperty('padding-right');
  }
  centre(h, l, r);
  var over = overflow(h, t, l, r);
  return over > 0 ? tighten(h, t, l, r, items, over, 4) : over;
}
function tighten(h, t, l, r, items, over, most){
  var n = items.length, i, m;
  // 1. padding; the links' two outer ends half as fast while the others have any to give (the text keeps off the rounded ends of
  //    the links' pill)
  for (var pass = 0; pass < 2; pass++) {
    var pads = [], wt = [], spare = 0;
    for (i = 0; i < n; i++) {
      m = getComputedStyle(items[i]);
      pads.push([px(m.paddingLeft), px(m.paddingRight)]);
      wt.push([pass || i ? 1 : 0.5, pass || i < n - 1 ? 1 : 0.5]);
      spare += Math.max(0, pads[i][0] - 1) * wt[i][0] + Math.max(0, pads[i][1] - 1) * wt[i][1];
    }
    if (spare <= 0) { continue; }
    var k = Math.min(1, over / spare);
    for (i = 0; i < n; i++) {
      items[i].style.setProperty('padding-left', (pads[i][0] - Math.max(0, pads[i][0] - 1) * wt[i][0] * k) + 'px', 'important');
      items[i].style.setProperty('padding-right', (pads[i][1] - Math.max(0, pads[i][1] - 1) * wt[i][1] * k) + 'px', 'important');
    }
    centre(h, l, r); over = overflow(h, t, l, r);
    if (over <= 0) { return over; }
  }
  // 2. the empty room inside the links
  var slack = [], room = 0, box, ink, rg = document.createRange();
  for (i = 0; i < n; i++) {
    box = items[i].getBoundingClientRect();
    rg.selectNodeContents(items[i]); ink = rg.getBoundingClientRect();
    var sl = ink.width ? Math.max(0, Math.min(ink.left - box.left - 1, SQUEEZE_MAX)) : 0;
    var sr = ink.width ? Math.max(0, Math.min(box.right - ink.right - 1, SQUEEZE_MAX)) : 0;
    slack.push([sl, sr]); room += sl + sr;
  }
  // more than once, as far as there is room: what the first link gives at its outer side doesn't make the row narrower, so one
  // pass stops 3 to 7 px short with an icon add-on. Words have next to no such room. Only once before step 3: the "CPU" word
  // gives way first, which keeps the links centred
  for (var go = 0; go < most && over > 0 && room > (go ? 2 * n : 0); go++) {
    var q = Math.min(1, over / room);
    for (i = 0; i < n; i++) {
      m = getComputedStyle(items[i]);
      items[i].style.setProperty('margin-left', (px(m.marginLeft) - slack[i][0] * q) + 'px', 'important');
      items[i].style.setProperty('margin-right', (px(m.marginRight) - slack[i][1] * q) + 'px', 'important');
      slack[i] = [slack[i][0] * (1 - q), slack[i][1] * (1 - q)];
    }
    room *= 1 - q;
    centre(h, l, r); over = overflow(h, t, l, r);
  }
  return over;
}
// each link's target from halfway to the previous link's text or icon to halfway to the next one's
function share(items){
  var n = items.length, i, a, b, box = [], ink = [], rg = document.createRange(), e;
  for (i = 0; i < n; i++) {
    box.push(items[i].getBoundingClientRect());
    rg.selectNodeContents(items[i]); e = rg.getBoundingClientRect();
    ink.push(e.width ? e : box[i]);
  }
  for (i = 0; i < n; i++) {
    a = i ? (ink[i - 1].right + ink[i].left) / 2 : box[i].left - 2;
    b = i < n - 1 ? (ink[i].right + ink[i + 1].left) / 2 : box[i].right + 2;
    e = getComputedStyle(items[i]);  // (the target is placed from inside the link's border)
    items[i].style.setProperty('--kc-hl', (a - box[i].left - px(e.borderLeftWidth)).toFixed(2) + 'px');
    items[i].style.setProperty('--kc-hr', (box[i].right - px(e.borderRightWidth) - b).toFixed(2) + 'px');
  }
}
function later(){ if (!pending) { pending = requestAnimationFrame(fit); } }
function inkOf(el){
  // an element's colour as drawn: its colour's alpha times every opacity up to the page
  var c = getComputedStyle(el).color.match(/[0-9.]+/g); if (!c || c.length < 3) { return ''; }
  var a = c.length > 3 ? parseFloat(c[3]) : 1;
  for (var e = el; e && e !== document.documentElement; e = e.parentElement) {
    a *= parseFloat(getComputedStyle(e).opacity) || 1; }
  return 'rgba(' + c[0] + ', ' + c[1] + ', ' + c[2] + ', ' + a.toFixed(3) + ')';
}
// who stands where, upright and sideways alike: ☰ and the readout at the left; RWKV, the time and the battery at the right
function place(){
  // (the fork finds RWKV, its link with the status dot, by its id, wherever it is)
  var h = document.querySelector('.header'); if (!h) { return; }
  var l = h.querySelector('.left-tray'), r = h.querySelector('.right-tray');
  var rw = document.getElementById('rwkv'), m = document.getElementById('kc-menu');
  if (m && l && l.firstElementChild !== m) { l.insertBefore(m, l.firstChild); }
  if (rw) {
    if (r && (rw.parentNode !== r || r.firstElementChild !== rw)) { r.insertBefore(rw, r.firstChild); }
    else if (!r && l && rw.parentNode !== l) { l.appendChild(rw); }
  }
  var u = document.getElementById('kc-usage');
  // RWKV's word, the readout, the time and the controller's sign take ☰'s ink, which is the links': its colour times the opacity above it, so it
  // matches wherever a grey comes from (an icon add-on's). RWKV's status dot keeps its own colour
  var grey = m ? inkOf(m) : '';
  if (grey) {
    [rw, u, document.getElementById('kc-status'), document.getElementById('kc-pad')].forEach(function (e) {
      if (e && e.style.color !== grey) { e.style.color = grey; }
    });
  } else if (u && rw) { var c = getComputedStyle(rw).color; if (u.style.color !== c) { u.style.color = c; } }
  // the readout as bold as RWKV's word (its text may sit in a span inside the link)
  if (u && rw) { var tw = rw.querySelector('span') || rw, fw = getComputedStyle(tw).fontWeight;
    fw = parseInt(fw, 10) >= 600 ? fw : '600'; if (u.style.fontWeight !== fw) { u.style.fontWeight = fw; } }
  if (u && l) {
    var ui = u.closest('.tray-item') || u;
    var after = m;
    if (after && after.parentNode === l && after.nextElementSibling !== ui) { l.insertBefore(ui, after.nextSibling); }
    else if (!after && ui.parentNode !== l) { l.appendChild(ui); }
  }
  centre(h, l, r);
}
// The links centred on the screen whenever they fit: both side columns as wide as the wider tray. Without the room, the columns
// go back to each tray's own width and the links move off centre rather than under a tray.
function centreNeed(h, t, l, r){
  if (!l || !r || h.kcCentred) { return 0; }
  var cs = getComputedStyle(h), side = Math.max(l.scrollWidth, r.scrollWidth);
  return t.scrollWidth - (h.clientWidth - px(cs.paddingLeft) - px(cs.paddingRight) - 2 * side);
}
// what the links can give to be centred: 60% of their padding and of the empty room inside them (an icon's margins), so each
// keeps a fair target and the gaps stay even
function slackOf(items){
  var out = [], rg = document.createRange(), box, ink, m, i;
  for (i = 0; i < items.length; i++) {
    m = getComputedStyle(items[i]); box = items[i].getBoundingClientRect();
    rg.selectNodeContents(items[i]); ink = rg.getBoundingClientRect();
    var pl = Math.max(0, px(m.paddingLeft) - 1), pr = Math.max(0, px(m.paddingRight) - 1);
    var sl = ink.width ? Math.max(0, Math.min(ink.left - box.left - 1 - pl - px(m.borderLeftWidth), SQUEEZE_MAX)) : 0;
    var sr = ink.width ? Math.max(0, Math.min(box.right - ink.right - 1 - pr - px(m.borderRightWidth), SQUEEZE_MAX)) : 0;
    out.push([pl, pr, sl, sr]);
  }
  return out;
}
function giveable(items){
  var s = slackOf(items), g = 0;
  for (var i = 0; i < s.length; i++) { g += s[i][0] + s[i][1] + s[i][2] + s[i][3]; }
  return g * 0.6;
}
function closer(items, need){
  // padding first, then the room inside, each in proportion
  var s = slackOf(items), i, m, pads = 0, rest = 0;
  for (i = 0; i < s.length; i++) { pads += s[i][0] + s[i][1]; rest += s[i][2] + s[i][3]; }
  var k = pads > 0 ? Math.min(1, need / pads) : 0, left = need - k * pads;
  var q = rest > 0 && left > 0 ? Math.min(1, left / rest) : 0;
  for (i = 0; i < items.length; i++) {
    m = getComputedStyle(items[i]);
    items[i].style.setProperty('padding-left', (px(m.paddingLeft) - s[i][0] * k) + 'px', 'important');
    items[i].style.setProperty('padding-right', (px(m.paddingRight) - s[i][1] * k) + 'px', 'important');
    if (q) {
      items[i].style.setProperty('margin-left', (px(m.marginLeft) - s[i][2] * q) + 'px', 'important');
      items[i].style.setProperty('margin-right', (px(m.marginRight) - s[i][3] * q) + 'px', 'important');
    }
  }
}
function centre(h, l, r){
  if (!l || !r) { return; }
  h.style.removeProperty('grid-template-columns');
  h.kcCentred = false;
  var t = h.querySelector('.toolbar');
  var side = Math.max(l.scrollWidth, r.scrollWidth);
  var cs = getComputedStyle(h);
  var room = h.clientWidth - px(cs.paddingLeft) - px(cs.paddingRight);
  if (t && room - 2 * side >= t.scrollWidth) {
    h.style.setProperty('grid-template-columns', side + 'px minmax(0, 1fr) ' + side + 'px', 'important');
    h.kcCentred = true;
  } else if (t) {
    // too little room to centre them exactly (the readout beside ☰ is wider than RWKV): as near the middle as it goes, the spare
    // room, less the 8 px overflow() keeps, to the narrower side
    var lw = l.scrollWidth, rw = r.scrollWidth, spare = room - lw - rw - t.scrollWidth - 8;
    if (spare > 0) {
      var a = Math.max(0, Math.min(spare, (spare + rw - lw) / 2));
      h.style.setProperty('grid-template-columns', (lw + a) + 'px minmax(0, 1fr) ' + (rw + spare - a) + 'px', 'important');
    }
  }
}
function start(){
  var h = document.querySelector('.header'); if (!h) { return; }
  place();
  if (window.ResizeObserver) {
    var ro = new ResizeObserver(function(){ if (boxes(h) !== settled) { later(); } }); ro.observe(h);
    var l = h.querySelector('.left-tray'), r = h.querySelector('.right-tray'), t = h.querySelector('.toolbar');
    if (l) { ro.observe(l); } if (r) { ro.observe(r); } if (t) { ro.observe(t); }
  }
  window.addEventListener('resize', function(){ place(); later(); });
  // once more when everything is loaded, only if a size did change since (or an add-on's icons came)
  var done = function(){ if (h.querySelector('img') || boxes(h) !== settled) { later(); } };
  window.addEventListener('load', done);
  if (document.fonts && document.fonts.ready) { document.fonts.ready.then(done); }
  later();
}
window.kcFitTop = later;
if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', start); } else { start(); }
})();
