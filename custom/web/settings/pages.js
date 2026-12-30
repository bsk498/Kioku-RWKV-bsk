// Settings' page, 5 of 5: the pages, one over the other, going from one to the next, and `kc`, what Python calls
// (webprefs.py).
function make(key) {
  var e = el('div', 'pg'), room = el('div', 'room'), sc = el('div', 'sc'), col = el('div', 'col');
  var p = { key: key, e: e, sc: sc, col: col, have: [], pin: null, large: null };
  sc.append(col); room.append(sc); e.append(room);
  sc.addEventListener('scroll', function () {
    flag(room, 'moved', sc.scrollTop > 1);
    var big = p.large && sc.scrollTop > p.large.offsetHeight - 4;
    if (!!big !== !!p.big) { p.big = big; send(0, 'title', !!big); }
    var now = Date.now(); if (now - (p.told || 0) > 400) { p.told = now; send(0, 'busy'); }
  }, { passive: true });
  p.fill = function (d, ack) {
    if (d.pin) {
      if (!p.pin) { p.pin = pinned(); e.insertBefore(p.pin.e, room); }
      p.pin.set(d.pin, ack, e.isConnected && !e.classList.contains('off'));
    } else if (p.pin) { p.pin.e.remove(); p.pin = null; }
    d.b.forEach(function (b, i) {
      var h = p.have[i];
      if (!h || h.k !== b.k) {
        var x = blocks[b.k](b, p), old = h; h = p.have[i] = { k: b.k, x: x, had: '' };
        if (old) { old.x.e.replaceWith(x.e); } else { col.append(x.e); }
        if (b.k === 'h1') { p.large = x.e; }
      }
      var now = b.k === 'card' ? '' : JSON.stringify(b);
      if (b.k === 'card' || now !== h.had) { h.x.set(b, ack); h.had = now; }
    });
    while (p.have.length > d.b.length) { p.have.pop().x.e.remove(); }
  };
  return p;
}


var EASE = { duration: 380, easing: 'cubic-bezier(.32, .72, 0, 1)' };
function settle() { if (moving) { var m = moving; moving = null; m(); } }
function slide(under, over, forward, then) {
  settle();
  // (over is after under in the document already: put in again, a page would lose its place)
  under.e.classList.remove('off'); over.e.classList.remove('off');
  var still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var a = under.e.animate({ transform: ['none', 'translate3d(-30%, 0, 0)'] }, EASE),
    b = over.e.animate({ transform: ['translate3d(100%, 0, 0)', 'none'] }, EASE),
    c = under.e.animate({ opacity: [0, .12] },
      { duration: EASE.duration, easing: EASE.easing, pseudoElement: '::after' });
  if (!forward) {
    [a, b, c].forEach(function (x) {
      x.effect.updateTiming({ direction: 'reverse', easing: 'cubic-bezier(1, 0, .68, .28)' });
    });
  }
  var ended = false;
  function end() {
    if (ended) { return; }
    ended = true; [a, b, c].forEach(function (x) { x.cancel(); });
    under.e.classList.toggle('off', forward); then();
    if (moving === end) { moving = null; }
  }
  moving = end; b.onfinish = end;
  if (still) { end(); }
}
window.kc = {
  look: function (v) { Object.keys(v).forEach(function (k) { root.style.setProperty('--' + k, v[k]); }); },
  // pictures by name: "p12:3" is the third one of the widget 12, and takes the place of the second
  pics: function (p) {
    Object.keys(p).forEach(function (k) {
      var id = k.split(':')[0];
      if (id[0] === 'p') {
        Object.keys(pics).forEach(function (o) { if (o.split(':')[0] === id) { delete pics[o]; } });
      }
      pics[k] = p[k];
    });
  },
  forget: function (names) { names.forEach(function (n) { delete pics[n]; }); },
  // the page Python is on: d.key; a new one slides in, one further down the stack comes back
  show: function (d, ack, quick) {
    var top = pages[pages.length - 1], at = -1;
    pages.forEach(function (p, i) { if (p.key === d.key) { at = i; } });
    if (document.activeElement && document.activeElement !== document.body && !(top && top.key === d.key)) {
      document.activeElement.blur();
    }
    if (at >= 0) {
      var p = pages[at]; p.fill(d, ack);
      if (at < pages.length - 1) {
        var gone = pages.splice(at + 1), last = gone.pop();
        gone.forEach(function (g) { g.e.remove(); });
        if (quick) {
          settle(); p.e.classList.remove('off'); last.e.remove();
        } else { slide(p, last, false, function () { last.e.remove(); }); }
      }
    } else {
      var q = make(d.key); q.fill(d, ack); pages.push(q); stack.append(q.e);
      if (top && !quick) {
        slide(top, q, true, function () {});
      } else if (top) { settle(); top.e.classList.add('off'); }
    }
    send(0, 'shown', d.key);
    drawn(ack);
  },
  // Settings opened again: at its list, at the top, nothing searched for
  fresh: function () {
    settle(); pages.forEach(function (p) { p.e.remove(); }); pages = []; index = null;
  },
  index: function (list) { index = list; var p = pages[0]; if (p && p.search) { p.search.run(); } },
  reveal: function (id) {
    setTimeout(function () {
      var p = pages[pages.length - 1], r = p && p.e.querySelector('[data-id="' + id + '"]');
      if (!r) { return; }
      var y = r.getBoundingClientRect().top - p.sc.getBoundingClientRect().top + p.sc.scrollTop;
      p.sc.scrollTop = Math.max(0, y - p.sc.clientHeight * .3);
      r.classList.remove('flash'); void r.offsetWidth; r.classList.add('flash');
    }, 60);
  }
};
// the keyboard: room under the last row, and the field typed in stays in sight
var vv = window.visualViewport;
document.addEventListener('focusout', function () { setTimeout(function () { window.scrollTo(0, 0); }, 50); });
if (vv) {
  vv.addEventListener('resize', function () {
    var kb = Math.max(0, Math.round(window.innerHeight - vv.height));
    root.style.setProperty('--kb', (kb > 80 ? kb : 0) + 'px');
    if (kb > 80 && document.activeElement && document.activeElement.scrollIntoView) {
      document.activeElement.scrollIntoView({ block: 'center' });
    }
  });
}
(function ready() { if (typeof pycmd === 'function') { send(0, 'ready'); } else { setTimeout(ready, 30); } })();
