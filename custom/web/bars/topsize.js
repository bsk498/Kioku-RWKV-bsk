// Bar Style › Capsule: the top bar's page says how much room its capsule takes (topbar.py, _sized), at every change, and the view
// follows. Anki measures only when it draws the bar, but on its side the phone puts 6 px over the capsule, and a view that kept
// the upright height cuts its bottom edge straight. By the capsule, not the page: Anki makes the page's body as tall as the
// window at times.
(function(){
var said = '';
function send(){
  var d = document.documentElement, h = document.querySelector('.header'), w = window.innerWidth || 0;
  if (!h || w < 100 || !d.classList.contains('kc-caps') || document.body.classList.contains('hidden')) { return; }
  var r = h.getBoundingClientRect();
  if (r.height < 20) { return; }
  var need = Math.ceil(r.bottom + window.scrollY + (parseFloat(getComputedStyle(h).marginBottom) || 0) - 0.05);
  var now = need + ':' + w, short_ = window.innerHeight >= 8 && window.innerHeight < need - 1;
  if (short_) { now += ':' + window.innerHeight; }  // (told again when the view is still too low)
  if (now === said || !window.pycmd) { return; }
  said = now;
  pycmd('kctoph:' + need + ':' + w);
}
function later(){ requestAnimationFrame(function(){ requestAnimationFrame(send); }); }
function start(){
  var h = document.querySelector('.header'); if (!h) { return; }
  if (window.ResizeObserver) { new ResizeObserver(later).observe(h, {box: 'border-box'}); }
  window.addEventListener('resize', later);
  window.addEventListener('scroll', function(){ if (window.scrollY) { window.scrollTo(0, 0); } }, {passive: true});
  later();
}
if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', start); } else { start(); }
})();
