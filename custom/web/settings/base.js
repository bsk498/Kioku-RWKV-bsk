// Settings' page, 1 of 5: talking to Python, and what every part uses. webpage.py puts the five one after another in
// one function, so each sees what those before it define. What goes back to Python is {n, id, do, v}: n counts up, id
// is the row's or the control's number.
var root = document.documentElement, stack = document.getElementById('stack');
var n = 0, pics = {}, pages = [], index = null, moving = null;
function send(id, what, v) {
  n += 1;
  pycmd('kc:' + JSON.stringify({ n: n, id: id, do: what, v: v === undefined ? null : v }));
  return n;
}
window.addEventListener('error', function (e) {
  try {
    pycmd('kc:' + JSON.stringify({ n: 0, id: 0, do: 'error', v: String(e.message) + ' @' + e.lineno }));
  } catch (_) {}
});
// a finger that drags is told one step at a time, the newest once the last is on the screen: every step draws a
// picture, and a queue of them kept Kioku busy after the finger had gone
var step = 0, since = 0, later = null;
function drag(id, what, v) {
  if (step && Date.now() - since < 800) { later = [id, what, v]; return; }
  later = null; since = Date.now(); step = send(id, what, v);
}
function drawn(ack) { if (step && ack >= step) { step = 0; if (later) { drag.apply(null, later); } } }
function dragged(id, what, v) { step = 0; later = null; return send(id, what, v); }
function el(tag, cls, text) {
  var e = document.createElement(tag);
  if (cls) { e.className = cls; }
  if (text !== undefined && text !== null) { e.textContent = text; }
  return e;
}
function flag(e, cls, on) { e.classList.toggle(cls, !!on); }

// a row goes gray under a finger that stays, not under one that scrolls
var lit = null, wait = 0;
function unlit(late) {
  clearTimeout(wait);
  var e = lit; lit = null;
  if (e) {
    if (late) { setTimeout(function () { e.classList.remove('hl'); }, 90); } else { e.classList.remove('hl'); }
  }
}
document.addEventListener('touchstart', function (e) {
  unlit();
  var t = e.target.closest('.step i, .row.nav, .row.act, .row.tap');
  if (!t || e.touches.length > 1) { return; }
  if (t.classList.contains('row') && e.target.closest('.step, .btn')) { return; }
  wait = setTimeout(function () { lit = t; t.classList.add('hl'); }, t.classList.contains('row') ? 70 : 0);
}, { passive: true });
document.addEventListener('touchmove', function () { unlit(); }, { passive: true });
document.addEventListener('touchend', function () { unlit(true); }, { passive: true });
document.addEventListener('touchcancel', function () { unlit(); }, { passive: true });
