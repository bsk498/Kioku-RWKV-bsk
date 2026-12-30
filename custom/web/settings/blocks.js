// Settings' page, 4 of 5: what a page is made of from top to bottom: headers, gaps, cards, notes, the search field, and
// the preview over the part that scrolls.

function card(b) {
  var e = el('div', 'card'), have = [], seen = -1;
  return { e: e, set: function (b, ack) {
    var next = b.r.map(function (d, i) {
      var key = shape(d), old = have.filter(function (h) { return h.key === key; })[0];
      if (!old) { old = { key: key, r: rows[d.k](d), had: '' }; }
      var now = JSON.stringify(d);
      // (after an answer the controls are set again: a choice Python did not take leaves the row's data as it was)
      if (now !== old.had || ack < n || (ack !== seen && 'c' in d)) {
        old.r.set(JSON.parse(now), ack); old.had = now; flag(old.r.e, 'off', d.e === false && d.k !== 'pic');
      }
      old.r.e.classList.toggle('bare', !!d.bare);
      return old;
    });
    have.forEach(function (h) { if (next.indexOf(h) < 0) { h.r.e.remove(); } });
    next.forEach(function (h, i) { if (e.children[i] !== h.r.e) { e.insertBefore(h.r.e, e.children[i] || null); } });
    have = next; seen = ack;
  } };
}
function plain(tag, cls) {
  var e = el(tag, cls);
  return { e: e, set: function (b) {
    e.textContent = b.t || ''; flag(e, 'bad', b.bad); flag(e, 'first', b.first); flag(e, 'top', b.top);
  } };
}
// The search field and its results. The names of all settings (`index`) come from Python the first time it is used
function find(b, page) {
  var e = el('div'), f = el('div', 'find'), i = el('input'), x = el('b', '', '\u2715'), out = el('div');
  i.placeholder = 'Search'; i.enterKeyHint = 'search'; i.autocomplete = 'off';
  i.setAttribute('aria-label', 'Search settings');
  f.append(el('i'), i, x); e.append(f, out);
  // (as settingsearch.matches, which searches for the widgets)
  function rank(t, q, words) {
    return t.indexOf(q) === 0 ? 0 : t.indexOf(q) >= 0 ? 1
      : words.every(function (w) { return t.indexOf(w) >= 0; }) ? 2 : 3;
  }
  function run() {
    var words = i.value.toLowerCase().split(/\s+/).filter(Boolean), q = words.join(' ');
    flag(f, 'full', i.value); out.textContent = '';
    [].forEach.call(page.col.children, function (c) {
      if (c !== e && c.tagName !== 'H1') { c.style.display = q ? 'none' : ''; }
    });
    if (!q) { return; }
    if (!index) { send(0, 'index'); out.append(el('div', 'note none', 'Searching\u2026')); return; }
    var got = [];
    index.forEach(function (it, k) {
      var all = (it[0] + ' ' + it[1]).toLowerCase();
      if (words.every(function (w) { return all.indexOf(w) >= 0; })) {
        got.push([rank(it[0].toLowerCase(), q, words), k]);
      }
    });
    got.sort(function (a, b) { return a[0] - b[0] || a[1] - b[1]; });
    if (!got.length) { out.append(el('div', 'note none', 'No Results')); return; }
    var c = card(); out.append(el('div', 'gap first'), c.e);
    c.set({ r: got.slice(0, 40).map(function (g) {
      return { k: 'nav', id: 'f' + g[1], t: index[g[1]][0], s: index[g[1]][1], e: true };
    }) }, n);
  }
  i.addEventListener('focus', function () { if (!index) { send(0, 'index'); } });  // (the app starts on its list)
  i.addEventListener('input', run); page.search = { run: run, clear: function () { i.value = ''; run(); } };
  i.addEventListener('keydown', function (ev) { if (ev.key === 'Enter') { i.blur(); } });
  x.addEventListener('click', function () { page.search.clear(); i.focus(); });
  out.addEventListener('click', function () { i.blur(); });
  return { e: e, set: function () {} };
}
var blocks = {
  h1: function () { return plain('h1'); }, h2: function () { return plain('h2'); },
  gap: function () { return plain('div', 'gap'); }, note: function () { return plain('div', 'note'); },
  card: card, find: find
};

// A page's preview, over the part that scrolls. Its handle takes a tap, and it folds and unfolds with a finger anywhere
// on it. Folded, it stays so on every page that has one
function pinned() {
  var e = el('div', 'pin'), box = el('div', 'fold'), win = el('div', 'win'), c = card(), g = el('div', 'grab');
  var shut = null, want = false, sent = 0, from = null, moved = false, ending = 0;
  g.setAttribute('role', 'button'); g.append(el('span', '', 'Preview'), el('i'));
  win.append(c.e); box.append(win, g); e.append(box);
  function empty() { return !c.e.childElementCount; }  // (no picture of a folded one is drawn)
  function lay(soft) {
    clearTimeout(ending); flag(e, 'soft', soft);
    if (soft) { win.style.height = win.offsetHeight + 'px'; void win.offsetHeight; }
    shut = want; flag(e, 'shut', want);
    g.setAttribute('aria-label', want ? 'Show preview' : 'Hide preview');
    g.setAttribute('aria-expanded', want ? 'false' : 'true');
    win.style.height = want ? '0px' : soft ? c.e.offsetHeight + 'px' : '';
    if (soft) {
      ending = setTimeout(function () { flag(e, 'soft', false); if (!want) { win.style.height = ''; } }, 360);
    }
  }
  function ask(v) { want = v; sent = send(0, 'fold', v); if (v || !empty()) { lay(true); } }
  e.addEventListener('click', function (ev) {
    if (moved) { moved = false; return; }
    if (shut || !ev.detail || ev.clientY > g.getBoundingClientRect().top - 12) { ask(!want); }  // (detail 0: VoiceOver)
  });
  e.addEventListener('pointerdown', function (ev) {
    from = { y: ev.clientY, h: win.offsetHeight, last: ev.clientY, at: ev.timeStamp, v: 0 }; moved = false;
  });
  e.addEventListener('pointermove', function (ev) {
    if (!from) { return; }
    if (!moved) {
      if (Math.abs(ev.clientY - from.y) < 6) { return; }
      moved = true; from.y = ev.clientY; clearTimeout(ending); flag(e, 'soft', false);
      try { e.setPointerCapture(ev.pointerId); } catch (_) {}
      if (empty()) { sent = send(0, 'fold', false); }
    }
    var t = ev.timeStamp - from.at;
    if (t > 0) {
      from.v = .7 * (ev.clientY - from.last) / t + .3 * from.v; from.at = ev.timeStamp; from.last = ev.clientY;
    }
    win.style.height = Math.max(0, Math.min(c.e.offsetHeight, from.h + ev.clientY - from.y)) + 'px';
  });
  function end(ev) {
    var f = from; from = null;
    if (!f || !moved) { return; }
    var v = ev.timeStamp - f.at > 120 ? 0 : f.v;
    ask(v < -.25 || (v < .25 && win.offsetHeight < c.e.offsetHeight / 2));
  }
  e.addEventListener('pointerup', end); e.addEventListener('pointercancel', end);
  return { e: e, set: function (d, ack, soft) {
    if (sent <= ack) { want = d.f; }
    if (d.r.length) { c.set(d, ack); }
    if (shut !== want && (want || !empty()) && !(from && moved)) { lay(soft && shut !== null); }
  } };
}
