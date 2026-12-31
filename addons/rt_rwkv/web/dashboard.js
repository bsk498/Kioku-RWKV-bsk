/* The dashboard's page: its tabs, the values of its charts, and what it tells window.py (rt:tab, rt:size). */

function rtTab(name) {
  if (!document.querySelector('#tab-' + name + '.on')) window.scrollTo(0, 0);  // (its buttons are at the top)
  document.querySelectorAll('nav button[data-tab]').forEach(function (b) {
    b.classList.toggle('on', b.dataset.tab === name);
    if (b.dataset.tab === name && b.scrollIntoView) b.scrollIntoView({block: 'nearest', inline: 'center'});
  });
  document.querySelectorAll('.tab').forEach(function (t) { t.classList.toggle('on', t.id === 'tab-' + name); });
  pycmd('rt:tab:' + name);
}

function rtSet(id, html) {
  var el = document.getElementById(id);
  if (!el) return;
  el.innerHTML = html;
  if (el.querySelector('#speed-decks')) rtDecks();
}

/* The Speed tab's decks (decks_part.py): each row is there, and says which deck it is in and its place in either order.
   It shows while the decks it is in are open. What was opened or closed stays so when the tab is built again. */
var rtOpen = new Map(), rtWhole = new Set();  // by deck: opened or closed by hand; its long list shows whole

function rtDecks() {
  var list = document.getElementById('speed-decks');
  var open = new Map([['', true]]), before = new Map(), most = new Map();
  if (!list) return;
  var rows = Array.from(list.children);
  rows.forEach(function (row) {
    var d = row.dataset;
    if (d.first && !rtWhole.has(d.in)) most.set(d.in, +d.first);
  });
  rows.forEach(function (row) {  // (a deck comes before what is in it)
    var d = row.dataset, there = open.get(d.in);
    if (d.first) {
      there = there && most.has(d.in);
    } else {
      before.set(d.in, (before.get(d.in) || 0) + 1);
      there = there && before.get(d.in) <= (most.get(d.in) || Infinity);
      open.set(d.id, there && (rtOpen.has(d.id) ? rtOpen.get(d.id) : d.open === '1'));
      if (d.open) row.setAttribute('aria-expanded', open.get(d.id));
    }
    row.hidden = !there;
  });
}

function rtDecksBy(order) {
  var list = document.getElementById('speed-decks');
  if (!list) return;
  list.dataset.by = order;
  Array.from(list.children).sort(function (a, b) { return a.dataset[order] - b.dataset[order]; })
    .forEach(function (row) { list.appendChild(row); });
  rtDecks();
  pycmd('rt:decksby:' + order);
}

document.addEventListener('click', function (e) {
  var row = e.target && e.target.closest ? e.target.closest('.items > *') : null, d = row && row.dataset;
  if (!d) return;
  if (d.card) {
    pycmd('rt:browse:' + d.card);
  } else if (d.open) {
    rtOpen.set(d.id, row.getAttribute('aria-expanded') !== 'true');
    rtDecks();
  } else if (d.first && e.target.closest('button')) {
    rtWhole.add(d.in);
    rtDecks();
  }
});

/* What is no <button> but acts as one, with a keyboard */
document.addEventListener('keydown', function (e) {
  if ((e.key === 'Enter' || e.key === ' ') && e.target.matches && e.target.matches('[role=button]')) {
    e.preventDefault();
    e.target.click();
  }
});

/* A chart's values show on hover with a mouse. A tap or a click shows them in a small box, the only way to read
   them on a touch screen. */
(function () {
  var tip = null, lit = null;

  function hide() {
    if (tip) { tip.remove(); tip = null; }
    if (lit) { lit.classList.remove('on'); lit = null; }
  }

  /* A line's points are too small to tap, and most aren't drawn: a tap takes the nearest one within 28 px, and marks it */
  function near(svg, x, y) {
    var best = null, d2 = 28 * 28;
    svg.querySelectorAll('circle').forEach(function (c) {
      var t = c.querySelector(':scope > title');
      if (!t) return;
      var r = c.getBoundingClientRect(), dx = r.left + r.width / 2 - x, dy = r.top + r.height / 2 - y;
      if (dx * dx + dy * dy < d2) { d2 = dx * dx + dy * dy; best = t; }
    });
    return best;
  }

  /* the title of what was tapped, or of the closest thing round it that has one */
  function titleOf(el) {
    while (el && el.tagName && el.tagName.toLowerCase() !== 'svg') {
      var t = el.querySelector(':scope > title');
      if (t) return t;
      el = el.parentNode;
    }
    return null;
  }

  function show(text, clickX, clickY) {
    tip = document.createElement('div');
    tip.className = 'rt-tip';
    tip.textContent = text;
    document.body.appendChild(tip);
    var x = clickX + 12, y = clickY + 12, r = tip.getBoundingClientRect();
    if (x + r.width > window.innerWidth - 6) x = Math.max(6, clickX - r.width - 12);
    if (y + r.height > window.innerHeight - 6) y = Math.max(6, clickY - r.height - 12);
    tip.style.left = x + 'px';
    tip.style.top = y + 'px';
  }

  document.addEventListener('click', function (e) {
    hide();
    var svg = e.target && e.target.closest ? e.target.closest('svg.chart') : null;
    if (!svg) return;
    var t = near(svg, e.clientX, e.clientY) || titleOf(e.target);
    if (!t || !t.textContent) return;
    lit = t.parentNode;
    lit.classList.add('on');
    show(t.textContent, e.clientX, e.clientY);
  }, true);
  window.addEventListener('scroll', hide, true);
  window.addEventListener('resize', hide);
})();

/* The range tapped is lit at once: its figures come once they are read */
document.addEventListener('click', function (e) {
  var seg = e.target && e.target.closest ? e.target.closest('.seg') : null;
  if (seg) seg.parentNode.querySelectorAll('.seg').forEach(function (b) {
    b.classList.toggle('on', b === seg);
    b.setAttribute('aria-pressed', b === seg);
  });
});

/* How tall the tabs are (over the settings, which are the window's own controls, only they are left of the page), how
   wide a card is inside, and whether two stand in a row: the charts are drawn as wide as they show (charts.fit) */
function rtSize() {
  var nav = document.querySelector('nav'), main = document.querySelector('main');
  if (!nav || !main) return;
  var s = getComputedStyle(main), wide = main.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight);
  var two = window.matchMedia('(min-width: 901px)').matches ? 1 : 0;
  pycmd('rt:size:' + Math.ceil(nav.getBoundingClientRect().bottom) + ':' + Math.round(wide - 32) + ':' + two);
}
rtSize();
window.addEventListener('resize', rtSize);
(function () {
  var b = document.querySelector('nav button.on');
  if (b && b.scrollIntoView) b.scrollIntoView({block: 'nearest', inline: 'nearest'});
})();
