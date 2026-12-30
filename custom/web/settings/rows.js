// Settings' page, 3 of 5: the rows of a card, one maker for each kind (rows.py). A row is made once and set again with
// every push that changed it.

// what a row is made of: a row that keeps it is set, else another one is made
function shape(d) {
  return d.k + '|' + d.id + '|' + (d.s !== undefined) + '|' + !!d.i + '|' +
    (d.c || []).map(function (c) { return c.k + c.id; }).join(',');
}
function base(d, cls) { var e = el('div', 'row ' + cls); e.dataset.id = d.id; return e; }
var rows = {
  nav: function (d) {
    var e = base(d, 'nav' + (d.i ? ' ic' : '')), t = el('div', 't'), a = el('div', 't');
    var s = null, v = el('span', 'v'), img = null;
    if (d.i) { img = el('img', 'badge'); e.append(img); }
    if (d.s !== undefined) { s = el('div', 's'); t.append(a, s); e.classList.add('two'); } else { a = t; }
    e.append(t, v, el('i', 'chev'));
    e.setAttribute('role', 'button');
    e.addEventListener('click', function () { if (r.d.e) { send(r.d.id, 'click'); } });
    var r = { e: e, set: function (d) {
      r.d = d; a.textContent = d.t; v.textContent = d.d || ''; v.style.display = d.d ? '' : 'none';
      if (s) { s.textContent = d.s; } if (img) { img.src = pics[d.i] || ''; }
    } };
    return r;
  },
  act: function (d) {
    var e = base(d, 'act'), t = el('div', 't');
    e.append(t); e.setAttribute('role', 'button');
    e.addEventListener('click', function () { if (r.d.e) { send(r.d.id, 'click'); } });
    var r = { e: e, set: function (d) { r.d = d; t.textContent = d.t; flag(e, 'danger', d.x); } };
    return r;
  },
  check: function (d) {
    var e = base(d, 'tap'), t = el('div', 't'), m = el('i', 'tick'), sent = 0;
    e.append(t, m); e.setAttribute('role', 'checkbox');
    e.addEventListener('click', function () {
      if (r.d.e) { r.d.v = !r.d.v; flag(m, 'on', r.d.v); sent = send(r.d.id, 'click'); }
    });
    var r = { e: e, set: function (d, ack) {
      if (sent > ack) { return; }
      r.d = d; t.textContent = d.t; flag(m, 'on', d.v); e.setAttribute('aria-checked', d.v ? 'true' : 'false');
    } };
    return r;
  },
  say: function (d) {
    var e = base(d, 'say'), t = el('div', 't');
    e.append(t);
    return { e: e, set: function (d) { t.textContent = d.t; } };
  },
  row: function (d) {
    var e = base(d, ''), t = el('div', 't'), a = el('div'), s = null, cs = [];
    if (d.s !== undefined) { s = el('div', 's'); t.append(a, s); e.classList.add('two'); } else { a = t; }
    if (d.t) { e.append(t); }
    (d.c || []).forEach(function (cd) { var c = kinds[cd.k](cd); c.name = d.t; cs.push(c); e.append(c.e); });
    var one = cs.length === 1 ? cs[0] : null, sw = cs.filter(function (c) { return c.tap; })[0];
    if (one && (d.c[0].k === 'sel')) { e.classList.add('solo', 'tap'); }
    if (sw) {
      sw.e.setAttribute('aria-label', d.t);
      e.addEventListener('click', function (ev) {
        if (sw.d.e && !ev.target.closest('.pick, .num, input')) { sw.tap(); }
      });
    }
    return { e: e, set: function (d, ack) {
      a.textContent = d.t; if (s) { s.textContent = d.s; } flag(e, 'wait', d.w);
      // a value that can't stand beside its name in one line goes under it
      var long = (d.c || []).some(function (c) {
        return (c.k === 'val' && c.t.length > 26) || (c.k === 'text' && d.t.length > 24);
      });
      t.style.setProperty('--need',
        long ? '100%' : Math.min(d.c && d.c[0] && d.c[0].k === 'text' ? 24 : 14, d.t.length) * .92 + 'ch');
      (d.c || []).forEach(function (cd, i) { if (!held(cs[i], ack)) { cs[i].set(cd); } });
    } };
  },
  pic: function (d) {
    var e = base(d, 'pic' + (d.pad ? ' pad' : '') + (d.bare ? ' bare' : '')), img = el('img'), on = false;
    e.append(img);
    function at(ev) {
      var b = img.getBoundingClientRect(), p = ev.changedTouches ? ev.changedTouches[0] : ev;
      return [(p.clientX - b.left) * r.d.w / b.width, (p.clientY - b.top) * r.d.h / b.height];
    }
    function start(ev) {
      if (!r.d.hot || !r.d.e) { return; }
      var p = at(ev);
      on = r.d.hot.some(function (h) {
        return p[0] >= h[0] && p[1] >= h[1] && p[0] <= h[0] + h[2] && p[1] <= h[1] + h[3];
      });
      if (on) { ev.preventDefault(); send(r.d.id, 'down', p); }
    }
    function move(ev) { if (on) { ev.preventDefault(); drag(r.d.id, 'move', at(ev)); } }
    function end(ev) { if (on) { on = false; dragged(r.d.id, 'end', at(ev)); } }
    img.addEventListener('touchstart', start, { passive: false });
    img.addEventListener('touchmove', move, { passive: false });
    img.addEventListener('touchend', end); img.addEventListener('touchcancel', end);
    var r = { e: e, set: function (d) {
      r.d = d; img.alt = d.name || ''; img.style.aspectRatio = d.w + '/' + d.h;
      if (pics[d.src]) { img.src = pics[d.src]; }
    } };
    return r;
  },
  sws: function (d) {
    var e = base(d, 'sws'), h = el('div', 'h'), t = el('span'), v = el('b'), g = el('div', 'g'), had = '', sent = 0;
    h.append(t, v); e.append(h, g);
    function mark() {
      r.d.o.forEach(function (o, i) {
        flag(g.children[i], 'on', o[0] === r.d.v);
        if (o[0] === r.d.v) { v.textContent = o[1]; }
      });
    }
    var r = { e: e, set: function (d, ack) {
      if (sent > ack) { return; }
      r.d = d; t.textContent = d.t;
      var key = JSON.stringify(d.o);
      if (key !== had) {
        had = key; g.textContent = '';
        d.o.forEach(function (o) {
          var i = el('i');
          i.style.setProperty('--c',
            o[2] === o[3] ? o[2] : 'linear-gradient(135deg, ' + o[2] + ' 50%, ' + o[3] + ' 50%)');
          i.setAttribute('role', 'button'); i.setAttribute('aria-label', o[1]);
          i.addEventListener('click', function () {
            if (r.d.e && r.d.v !== o[0]) { r.d.v = o[0]; mark(); sent = send(r.d.id, 'pick', o[0]); }
          });
          g.append(i);
        });
      }
      mark();
    } };
    return r;
  },
  ord: function (d) {
    var e = base(d, 'ord'), had = '', drag = null;
    function grip(line, g) {
      g.addEventListener('pointerdown', function (ev) {
        g.setPointerCapture(ev.pointerId);
        drag = { y: ev.clientY, from: [].indexOf.call(e.children, line) }; line.classList.add('lift');
      });
      g.addEventListener('pointermove', function (ev) {
        if (!drag) { return; }
        var dy = ev.clientY - drag.y;
        var to = Math.max(0, Math.min(e.children.length - 1, drag.from + Math.round(dy / 48)));
        drag.to = to; line.style.transform = 'translateY(' + dy + 'px)';
        [].forEach.call(e.children, function (o, i) {
          if (o === line) { return; }
          o.style.transition = 'transform .16s';
          o.style.transform = i > drag.from && i <= to ? 'translateY(-48px)'
            : i < drag.from && i >= to ? 'translateY(48px)' : '';
        });
      });
      function done() {
        if (!drag) { return; }
        var from = drag.from, to = drag.to; drag = null; line.classList.remove('lift');
        [].forEach.call(e.children, function (o) { o.style.transition = ''; o.style.transform = ''; });
        if (to === undefined || to === from) { return; }
        var keys = r.d.o.slice(), x = keys.splice(from, 1)[0]; keys.splice(to, 0, x);
        r.d.o = keys; fill(); send(r.d.id, 'order', keys.map(function (o) { return o[0]; }));
      }
      g.addEventListener('pointerup', done); g.addEventListener('pointercancel', done);
    }
    function fill() {
      had = JSON.stringify(r.d.o); e.textContent = '';
      r.d.o.forEach(function (o) {
        var l = el('div'), g = el('i', 'grip');
        l.append(el('span', '', o[1]), g); e.append(l); grip(l, g);
      });
      if (!r.d.o.length) { e.append(el('div', '', 'No fields chosen')); }
    }
    var r = { e: e, set: function (d) { r.d = d; if (!drag && JSON.stringify(d.o) !== had) { fill(); } } };
    return r;
  }
};
