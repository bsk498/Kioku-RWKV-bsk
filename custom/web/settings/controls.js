// Settings' page, 2 of 5: what stands at the right end of a row, one maker for each kind that rows.py and
// webreader.py name. `set` shows what Python sent; a finger's change shows at once and is sent.
// what a finger changed holds until Python has seen it
function held(c, ack) { return c.sent > ack; }

var kinds = {
  sw: function (d) {
    var e = el('span', 'sw'), c = { e: e, sent: 0 };
    e.setAttribute('role', 'switch');
    c.set = function (d) { c.d = d; flag(e, 'on', d.v); e.setAttribute('aria-checked', d.v ? 'true' : 'false'); };
    c.tap = function () { c.d.v = !c.d.v; c.set(c.d); c.sent = send(c.d.id, 'set', c.d.v); };
    return c;
  },
  sel: function () {
    var e = el('span', 'pick'), t = el('span'), s = el('select'), c = { e: e, sent: 0 }, had = '';
    e.append(t, el('i', 'ud'), s);
    c.set = function (d) {
      c.d = d;
      var key = JSON.stringify(d.o);
      if (key !== had) {
        had = key; s.textContent = '';
        d.o.forEach(function (o, i) { var x = el('option', '', o); x.value = i; s.append(x); });
      }
      s.value = String(d.v); s.disabled = !d.e; t.textContent = d.o[d.v] || '';
      s.setAttribute('aria-label', c.name || '');
    };
    s.addEventListener('change', function () {
      c.d.v = +s.value; t.textContent = c.d.o[c.d.v]; c.sent = send(c.d.id, 'pick', c.d.v); s.blur();
    });
    return c;
  },
  num: function () {
    var e = el('span', 'num'), i = el('input'), st = el('span', 'step'), a = el('i'), b = el('i');
    var c = { e: e, sent: 0 };
    i.inputMode = 'numeric'; i.autocomplete = 'off';
    st.append(a, b); e.append(i, st);
    function shown(d) { return d.zero && d.v === d.lo ? d.zero : d.pre + d.v + d.suf; }
    function show() {
      var d = c.d;
      if (document.activeElement !== i) {
        i.value = shown(d);
        i.style.width = Math.max(2, i.value.length * (i.value.length > 8 ? .88 : 1) + .6) + 'ch';
      }
      flag(a, 'no', !d.e || d.v <= d.lo); flag(b, 'no', !d.e || d.v >= d.hi);
    }
    function to(v) {
      v = Math.max(c.d.lo, Math.min(c.d.hi, v));
      if (v === c.d.v || !c.d.e) { show(); return; }
      c.d.v = v; show(); c.sent = send(c.d.id, 'set', v);
    }
    c.set = function (d) { c.d = d; i.disabled = !d.e; i.setAttribute('aria-label', c.name || ''); show(); };
    i.addEventListener('focus', function () {
      i.value = c.d.v; i.style.width = '5ch';
      // (select() on a field left meanwhile would focus it again)
      setTimeout(function () { if (document.activeElement === i) { i.select(); } }, 0);
    });
    i.addEventListener('keydown', function (ev) { if (ev.key === 'Enter') { i.blur(); } });
    i.addEventListener('blur', function () {
      var v = parseInt(i.value.replace(/[^0-9-]/g, ''), 10);
      if (isNaN(v)) { show(); } else { to(v); }
    });
    [[a, -1], [b, 1]].forEach(function (p) {
      var h = 0, ran = false;
      p[0].setAttribute('role', 'button'); p[0].setAttribute('aria-label', p[1] < 0 ? 'Decrease' : 'Increase');
      function stop() { clearInterval(h); clearTimeout(h); h = 0; }
      p[0].addEventListener('pointerdown', function () {
        stop(); ran = false;
        h = setTimeout(function () {
          ran = true; h = setInterval(function () { to(c.d.v + p[1] * c.d.step); }, 90);
        }, 400);
      });
      ['pointerup', 'pointercancel', 'pointerleave'].forEach(function (k) { p[0].addEventListener(k, stop); });
      p[0].addEventListener('click', function (ev) {
        ev.stopPropagation();
        if (!ran) { to(c.d.v + p[1] * c.d.step); }
        ran = false;
      });
    });
    return c;
  },
  text: function () {
    var i = el('input', 'txt'), c = { e: i, sent: 0 }, later = 0;
    i.autocomplete = 'off'; i.autocapitalize = 'off'; i.spellcheck = false;
    function out() { clearTimeout(later); later = 0; c.d.v = i.value; c.sent = send(c.d.id, 'text', i.value); }
    c.set = function (d) {
      c.d = d; i.type = d.pw ? 'password' : 'text'; i.placeholder = d.ph; i.readOnly = !!d.ro; i.disabled = !d.e;
      i.setAttribute('aria-label', c.name || d.ph);
      if (document.activeElement !== i && i.value !== d.v) { i.value = d.v; }
    };
    i.addEventListener('input', function () { clearTimeout(later); later = setTimeout(out, 250); });
    i.addEventListener('keydown', function (ev) { if (ev.key === 'Enter') { i.blur(); } });
    i.addEventListener('blur', function () { if (later || i.value !== c.d.v) { out(); } send(c.d.id, 'done'); });
    return c;
  },
  range: function () {
    var e = el('span', 'rng'), i = el('input'), x = el('img'), y = el('img'), c = { e: e, sent: 0 };
    i.type = 'range'; e.append(x, i, y);
    function at() { i.style.setProperty('--at', (100 * (i.value - i.min) / Math.max(1, i.max - i.min)) + '%'); }
    c.set = function (d) {
      c.d = d; i.min = d.lo; i.max = d.hi; i.disabled = !d.e; i.setAttribute('aria-label', d.name);
      x.src = pics[d.a] || ''; y.src = pics[d.b] || '';
      if (!c.down) { i.value = d.v; at(); }
    };
    i.addEventListener('input', function () { c.down = true; at(); drag(c.d.id, 'slide', +i.value); });
    i.addEventListener('change', function () { c.down = false; at(); c.sent = dragged(c.d.id, 'up', +i.value); });
    return c;
  },
  color: function () {
    var e = el('span', 'well'), i = el('input'), c = { e: e, sent: 0 };
    i.type = 'color'; e.append(i);
    c.set = function (d) {
      c.d = d; e.style.background = d.v; i.value = d.v; i.disabled = !d.e;
      i.setAttribute('aria-label', c.name || 'Color');
    };
    i.addEventListener('input', function () { e.style.background = i.value; });
    i.addEventListener('change', function () {
      c.d.v = i.value; e.style.background = i.value; c.sent = send(c.d.id, 'color', i.value);
    });
    return c;
  },
  btn: function () {
    var e = el('span', 'btn'), c = { e: e, sent: 0 };
    e.setAttribute('role', 'button');
    c.set = function (d) { c.d = d; e.textContent = d.t; e.style.opacity = d.e ? '' : '.4'; };
    e.addEventListener('click', function (ev) { ev.stopPropagation(); if (c.d.e) { send(c.d.id, 'click'); } });
    return c;
  },
  val: function () {
    var e = el('span', 'v'), c = { e: e, sent: 0 };
    c.set = function (d) { c.d = d; e.textContent = d.t; flag(e, 'bad', d.bad); };
    return c;
  }
};
