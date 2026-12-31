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

/* What a chart says of a place, in a small box over it. A finger that goes sideways along a chart reads it, column by
   column, until it is lifted; up and down it scrolls the page (touch-action). A tap reads what is under it or close by,
   and so does a mouse that is over it. What is said are the titles in the chart (charts.py). */
(function () {
  var CLOSE = 28;  // px: a line's points are too small for a finger, and most aren't drawn
  var START = 8;  // px sideways, and it isn't a tap any more
  var FINGER = 40;  // px over a finger, where it hides nothing
  var tip = null, read = null, lit = [], finger = null, slid = false;

  function hide() {
    if (tip) tip.remove();
    lit.forEach(function (el) { el.classList.remove('on'); });
    if (read && read.line) read.line.remove();
    tip = read = null;
    lit = [];
  }

  /* What there is to read, each with its place in the drawing's own px and its elements. What a chart's lines have over
     one another is one, but in a chart of single points (.points) */
  function places(svg) {
    if (svg.rtPlaces) return svg.rtPlaces;
    var by = new Map(), single = svg.classList.contains('points');
    svg.querySelectorAll('.hit, circle').forEach(function (el, i) {
      var title = el.querySelector(':scope > title'), of = function (name) { return +el.getAttribute(name); };
      if (!title) return;
      var bar = el.matches('.hit'), x = bar ? of('x') : of('cx'), y = bar ? of('y') : of('cy');
      var place = {left: x, right: x + of('width'), top: y, bottom: y + of('height'), bar: bar, all: [el],
                   text: title.textContent};
      var key = single ? i : place.left.toFixed(1) + bar, there = by.get(key);
      if (!there) {
        by.set(key, place);
        return;
      }
      there.top = Math.min(there.top, y);
      there.bottom = Math.max(there.bottom, y);
      there.all.push(el);
      there.text += place.text.slice(place.text.indexOf('\n'));  // (the first line is what both are of)
    });
    return (svg.rtPlaces = Array.from(by.values()));
  }

  /* The nearest place; along: whatever the height, else within CLOSE */
  function nearest(svg, x, y, along) {
    var box = svg.getBoundingClientRect(), px = svg.viewBox.baseVal.width / box.width, best = null, least = Infinity;
    var single = svg.classList.contains('points');
    x = (x - box.left) * px;
    y = (y - box.top) * px;
    places(svg).forEach(function (p) {
      var across = Math.max(p.left - x, 0, x - p.right), down = Math.max(p.top - y, 0, y - p.bottom);
      var far = along && !single ? across : Math.hypot(across, down);
      if (far < least) { least = far; best = p; }
    });
    return along || least <= CLOSE * px ? best : null;
  }

  /* How high the plot is: from its first line across to its last */
  function plot(svg) {
    var at = Array.from(svg.querySelectorAll('.grid'), function (line) { return +line.getAttribute('y1'); });
    return [Math.min.apply(null, at), Math.max.apply(null, at)];
  }

  function show(svg, place, y) {
    if (read === place) return;
    hide();
    read = place;
    lit = place.all;
    lit.forEach(function (el) { el.classList.add('on'); });
    var single = svg.classList.contains('points'), ends = plot(svg), middle = (place.left + place.right) / 2;
    if (!single && !place.bar) {
      place.line = document.createElementNS(svg.namespaceURI, 'line');
      [['x1', middle], ['x2', middle], ['y1', ends[0]], ['y2', ends[1]]].forEach(function (a) {
        place.line.setAttribute(a[0], a[1]);
      });
      place.line.setAttribute('class', 'at');
      svg.insertBefore(place.line, svg.firstChild);
    }
    tip = document.createElement('div');
    tip.className = 'rt-tip';
    tip.textContent = place.text;
    document.body.appendChild(tip);
    /* over the chart, or over a single point and the finger; where the page's own top is in the way, beside it */
    var box = svg.getBoundingClientRect(), px = box.width / svg.viewBox.baseVal.width;
    var nav = document.querySelector('nav'), least = (nav ? nav.getBoundingClientRect().bottom : 0) + 6;
    var over = box.top + px * (single ? place.top - 10 : ends[0]) - 4;
    if (single) over = Math.min(over, y - FINGER);
    var x = box.left + px * middle, left = x - tip.offsetWidth / 2, top = over - tip.offsetHeight;
    if (top < least) {
      top = least;
      left = x + FINGER + tip.offsetWidth < window.innerWidth - 6 ? x + FINGER : x - FINGER - tip.offsetWidth;
    }
    tip.style.left = Math.max(6, Math.min(window.innerWidth - tip.offsetWidth - 6, left)) + 'px';
    tip.style.top = top + 'px';
  }

  function chart(e) { return e.target && e.target.closest ? e.target.closest('svg.chart') : null; }

  function say(svg, e, along) {
    var place = nearest(svg, e.clientX, e.clientY, along);
    if (place) show(svg, place, e.clientY);
    else hide();
  }

  document.addEventListener('pointerdown', function (e) {
    if (!e.isPrimary) return;  // (a second finger: the first reads on)
    slid = false;
    finger = e.pointerType !== 'mouse' && chart(e) ? {on: chart(e), x: e.clientX, y: e.clientY} : null;
  });
  document.addEventListener('pointermove', function (e) {
    if (e.pointerType === 'mouse') {
      var svg = chart(e);
      if (!svg) { if (read && !finger) hide(); return; }
      places(svg);
      svg.querySelectorAll('title').forEach(function (t) { t.remove(); });  // (or the browser shows them as well)
      say(svg, e, false);
    } else if (finger && e.isPrimary) {
      var across = Math.abs(e.clientX - finger.x);
      if (!slid && (across < START || across <= Math.abs(e.clientY - finger.y))) return;
      slid = true;
      if (finger.on.isConnected) say(finger.on, e, true);
      else hide();  // (drawn again meanwhile)
    }
  });
  function lifted(e) {  // (or cancelled: the page scrolls, or iOS goes back)
    if (!e.isPrimary) return;
    if (slid) hide();
    finger = null;
  }
  window.addEventListener('pointerup', lifted);
  window.addEventListener('pointercancel', lifted);
  document.addEventListener('click', function (e) {
    var svg = chart(e);
    if (slid) return;
    hide();
    if (svg) say(svg, e, false);
  }, true);
  document.documentElement.addEventListener('mouseleave', hide);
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
