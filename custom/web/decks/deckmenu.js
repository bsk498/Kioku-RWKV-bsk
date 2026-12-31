// A deck's actions on the deck list (deckmenu.py): the sheet from the bottom, the held deck with its menu, Delete's question,
// a row slid aside, a deck carried to another. Python sends it when it is first needed and then calls kcDeck and kcDeckAsk;
// hold.js calls kcDeckDrag. Listeners are on the page, not on each row; nothing runs until a finger is on one.
(function () {
  if (window.kcDeck) { return; }
  var c = __CONFIG__, over = null, open = null, drag = null, held = null, eat = 0;
  var style = document.createElement("style");
  style.id = "kd-style"; style.textContent = __STYLE__;
  document.head.appendChild(style);
  // SF Symbols' shapes, simplified
  var P = ' fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>';
  function dot(x) { return '<circle cx="' + x + '" cy="12" r="1.7" fill="currentColor"/>'; }
  var ICONS = {
    rename: '<path d="M4.5 19.5l1-4L16.8 4.2a1.7 1.7 0 0 1 2.4 0l.6.6a1.7 1.7 0 0 1 0 2.4L8.5 18.5z M14.8 6.2l3 3"' + P,
    options: '<path d="M4 7h9M18 7h2M4 17h2M11 17h9"' + P + '<circle cx="15.5" cy="7" r="2.4"' + P + '<circle cx="8.5" cy="17" r="2.4"' + P,
    "export": '<path d="M12 15V3.5M8 7l4-3.8L16 7M7.5 10.5H6A1.8 1.8 0 0 0 4.2 12.3v6.4A1.8 1.8 0 0 0 6 20.5h12a1.8 1.8 0 0 0 1.8-1.8v-6.4A1.8 1.8 0 0 0 18 10.5h-1.5"' + P,
    "delete": '<path d="M4.5 6.5h15M9.5 6.3V4.8a1.3 1.3 0 0 1 1.3-1.3h2.4a1.3 1.3 0 0 1 1.3 1.3v1.5M6.3 6.5l.9 12.2a2 2 0 0 0 2 1.8h5.6a2 2 0 0 0 2-1.8l.9-12.2M10 10.5v6M14 10.5v6"' + P,
    study: '<rect x="7" y="3.5" width="12.5" height="14" rx="2.8"' + P + '<path d="M4.5 7.5v9.7a3.3 3.3 0 0 0 3.3 3.3h7.7"' + P,
    colour: '<circle cx="12" cy="12" r="8.5"' + P + '<path d="M12 3.5v17"' + P + '<path d="M12 3.5a8.5 8.5 0 0 1 0 17z" fill="currentColor"/>',
    rwkv: '<path d="M4 15l4-5 3.5 3.5L20 6M20 6h-4.5M20 6v4.5M4 20h16"' + P,
    more: dot(5.5) + dot(12) + dot(18.5)
  };
  function el(tag, cls, inside) {
    var e = document.createElement(tag);
    if (cls) { e.className = cls; }
    if (inside !== undefined) { e.innerHTML = inside; }
    return e;
  }
  function svg(name) { return '<svg viewBox="0 0 24 24" aria-hidden="true">' + ICONS[name] + '</svg>'; }

  // --- what opens over the page
  function close(then) {
    if (!over) { if (then) { then(); } return; }
    var o = over; over = null;
    o.classList.remove("kd-in");
    pycmd("kcdk:dim:0");
    setTimeout(function () { o.remove(); }, 260);
    if (then) { then(); }
  }
  function show(blur) {
    if (over) { over.remove(); }
    over = el("div", blur ? "kd-blur" : ""); over.id = "kd-over";
    var mine = over;
    over.addEventListener("click", function (e) { if (e.target === mine) { close(); } });
    document.body.appendChild(over);
    pycmd("kcdk:dim:" + (blur ? 2 : 1));
    requestAnimationFrame(function () { requestAnimationFrame(function () { mine.classList.add("kd-in"); }); });
    return over;
  }
  function head(d) {
    var h = el("div", "kd-head", d.cover), t = el("div"), n = el("div", "kd-name");
    n.textContent = d.name; t.style.minWidth = 0; t.appendChild(n); t.appendChild(el("div", "kd-counts", d.counts));
    h.appendChild(t);
    return h;
  }
  function run(d, i) {
    var row = d.rows[i];
    if (row.danger) { close(); setTimeout(function () { ask(d, i); }, 60); return; }
    close(function () { pycmd("kcdk:run:" + d.did + ":" + i); });
  }
  function button(d, i) {
    var b = el("button", d.rows[i].danger ? "kd-red" : "", "<span></span>" + svg(d.rows[i].icon));
    b.firstChild.textContent = d.rows[i].text; b.type = "button";
    b.addEventListener("click", function () { run(d, i); });
    return b;
  }
  function ask(d, i) {
    var o = show(false), a = el("div", "", "<h2></h2><p></p><div></div>");
    a.id = "kd-ask"; a.setAttribute("role", "alertdialog");
    a.children[0].textContent = c.words.ask.replace("%s", d.name); a.children[1].textContent = d.why || c.words.why;
    var no = el("button"), yes = el("button", "kd-red");
    no.textContent = c.words.cancel; yes.textContent = d.rows[i].text;
    no.addEventListener("click", function () { close(); });
    yes.addEventListener("click", function () { close(function () { pycmd("kcdk:run:" + d.did + ":" + i); }); });
    a.children[2].appendChild(no); a.children[2].appendChild(yes);
    o.appendChild(a);
  }
  function sheet(d) {
    var o = show(false), s = el("div"), list = el("div", "kd-list"), card = null, group = null;
    s.id = "kd-sheet"; s.setAttribute("role", "dialog");
    s.appendChild(el("div", "kd-grab")); s.appendChild(head(d)); s.appendChild(list);
    d.rows.forEach(function (r, i) {
      if (!card || r.group !== group || r.danger) {
        if (r.group && r.group !== group) { var g = el("div", "kd-group"); g.textContent = r.group; list.appendChild(g); }
        card = el("div", "kd-card"); list.appendChild(card); group = r.group;
      }
      card.appendChild(button(d, i));
    });
    o.appendChild(s);
    // dragged down by its top, or by the list when that is at its start
    var y = 0, by = 0, t0 = 0, on_ = false;
    s.addEventListener("touchstart", function (e) {
      on_ = !(list.contains(e.target) && list.scrollTop > 0); y = e.touches[0].clientY; by = 0; t0 = Date.now();
    }, {passive: true});
    s.addEventListener("touchmove", function (e) {
      if (!on_) { return; }
      by = Math.max(0, e.touches[0].clientY - y);
      if (by > 4) { s.style.transition = "none"; s.style.transform = "translateY(" + by + "px)"; }
    }, {passive: true});
    function back() { s.style.transition = ""; s.style.transform = ""; }
    s.addEventListener("touchend", function () {
      back();
      if (on_ && (by > 110 || (by > 30 && by / (Date.now() - t0) > .5))) { close(); }
    }, {passive: true});
    s.addEventListener("touchcancel", back, {passive: true});
  }
  function menu(d, row) {
    var o = show(true), lift = el("div"), m = el("div"), r = row.getBoundingClientRect();
    lift.id = "kd-lift"; lift.appendChild(head(d)); m.id = "kd-menu"; m.setAttribute("role", "menu");
    var group = "";
    d.rows.forEach(function (x, i) {
      if (x.group && x.group !== group) { var g = el("div", "kd-group"); g.textContent = x.group; m.appendChild(g); group = x.group; }
      m.appendChild(button(d, i));
    });
    o.appendChild(lift); o.appendChild(m);
    var h = lift.offsetHeight, mh = m.offsetHeight, room = innerHeight - 14, top_ = Math.max(12, r.top + r.height / 2 - h / 2);
    top_ = Math.max(12, Math.min(top_, room - h - 12 - mh));
    lift.style.top = top_ + "px"; m.style.top = top_ + h + 12 + "px"; m.style.left = lift.offsetLeft + "px";
    m.style.transformOrigin = "20% 0";
  }
  // The phone was turned: the held deck's menu and a row slid aside were placed for the screen as it was
  var wide = innerWidth;
  addEventListener("resize", function () {
    if (innerWidth === wide) { return; }
    wide = innerWidth;
    if (document.getElementById("kd-lift")) { close(); }
    shut();
  });
  window.kcDeckAsk = ask;
  window.kcDeck = function (d) {
    var row = document.getElementById(String(d.did));
    if (held) { return; }  // (carried off before its menu came)
    shut();
    if (d.how === "menu" && row) { menu(d, row); } else { sheet(d); }
  };

  // --- a deck carried to another
  function level(row) {  // (Anki indents a subdeck with no-break spaces)
    var n = row.querySelector("td.decktd").firstChild, m = n && n.nodeType === 3 && n.data.match(/ /g);
    return m ? m.length : 0;
  }
  function named(row) { return (row.querySelector("a.deck") || row).textContent.trim(); }
  function carry(row) {
    var rows = [].slice.call(document.querySelectorAll("tr.deck")), i = rows.indexOf(row), own = level(row), j;
    close(); shut();
    held = {row: row, own: [row], parent: null, over: null, x: 0, y: 0};
    for (j = i + 1; j < rows.length && level(rows[j]) > own; j++) { held.own.push(rows[j]); }
    for (j = i - 1; own && j >= 0; j--) { if (level(rows[j]) < own) { held.parent = rows[j]; break; } }
    held.own.forEach(function (r) { r.classList.add("kd-moving"); });
    var g = held.ghost = el("div", "", "<div><b></b><span></span></div>"), cover = row.querySelector(".kc-cover");
    g.id = "kd-ghost";
    if (cover) { g.insertBefore(cover.cloneNode(true), g.firstChild); }
    g.querySelector("b").textContent = named(row);
    document.body.appendChild(g);
    if (held.parent) {
      held.top = el("div"); held.top.id = "kd-top"; held.top.textContent = c.words.top;
      held.first = rows[0];
      document.body.appendChild(held.top);
      topEnd();
    }
    aim(null);
    held.timer = setInterval(function () {  // near an edge the list moves on
      var by = held.y < 70 ? held.y - 70 : held.y > innerHeight - 90 ? held.y - innerHeight + 90 : 0;
      if (by && held.y) { scrollBy(0, by / 6); carryTo(held.x, held.y); }
    }, 16);
  }
  // The main list's place: over the list's head, right above its first deck; scrolled away, at the screen's top. Where it ends:
  // all above that is the main list's too (the head, Today and the title, where a deck pulled up out of its parent goes)
  function topEnd() {
    held.first = document.querySelector("tr.deck:not(.kc-idle)") || held.first;  // (a sync may have made the rows anew, or put one above it)
    var row = held.first.getBoundingClientRect(), h = held.top.offsetHeight, y = Math.max(10, row.top - h - 1);
    if (y !== held.topY) { held.topY = y; held.top.style.transform = "translateY(" + y + "px)"; }
    if (row.width !== held.wide) {  // (the phone was turned)
      held.wide = row.width;
      var list = held.first.closest("table").getBoundingClientRect();
      held.top.style.left = list.left + "px"; held.top.style.width = list.width + "px";
    }
    return y + h;
  }
  function aim(at) {
    if (held.over) { held.over.classList.remove("kd-into"); }
    held.over = at;
    if (at) { at.classList.add("kd-into"); }
    held.ghost.querySelector("span").textContent = !at ? c.words.drag : at === held.top ? c.words.out : c.words.into.replace("%s", named(at));
  }
  function carryTo(x, y) {
    held.x = x; held.y = y;
    var w = held.ghost.offsetWidth, h = held.ghost.offsetHeight;
    held.ghost.style.transform = "translate(" + Math.max(8, Math.min(x - w / 2, innerWidth - w - 8)) + "px," + (y > h + 40 ? y - h - 26 : y + 34) + "px)";
    var up = held.top && y <= topEnd(), e = up ? held.top : document.elementFromPoint(x, y), at = e && e.closest && e.closest("#kd-top, tr.deck");
    if (at && (held.own.indexOf(at) >= 0 || at === held.parent || at.querySelector("a.filtered"))) { at = null; }
    if (at !== held.over) { aim(at || null); }
  }
  window.kcDeckDrag = function (what, a, b) {
    if (what === "begin") { carry(a); return; }
    if (!held) { return; }
    if (what === "move") { carryTo(a, b); return; }
    var l = held; held = null;
    clearInterval(l.timer);
    l.own.forEach(function (r) { r.classList.remove("kd-moving"); });
    if (l.over) { l.over.classList.remove("kd-into"); }
    if (l.top) { l.top.remove(); }
    l.ghost.style.opacity = 0;
    setTimeout(function () { l.ghost.remove(); }, 200);
    if (what === "drop" && l.over) { pycmd("kcdk:move:" + l.row.id + ":" + (l.over === l.top ? 0 : l.over.id)); }
  };

  // --- a row slid aside
  function cells(row, x) { for (var i = 0; i < row.cells.length; i++) { row.cells[i].style.transform = x ? "translateX(" + x + "px)" : ""; } }
  function place(o, x) {
    cells(o.row, x);
    o.box.style.width = Math.abs(x) + "px";
    if (x < 0) { o.box.style.left = "auto"; o.box.style.right = o.right + "px"; } else { o.box.style.right = "auto"; o.box.style.left = o.left + "px"; }
    o.x = x;
  }
  function shut() {
    if (!open) { return; }
    var o = open; open = null;
    o.row.classList.add("kd-back"); o.box.classList.add("kd-back"); place(o, 0);
    setTimeout(function () { o.row.classList.remove("kd-back"); o.box.remove(); if (!open) { o.table.style.clipPath = ""; } }, 310);
  }
  window.kcShut = function () {  // (the rows change under it: inplace.js)
    var o = open || (drag && drag.o);
    open = drag = null;
    if (o) { place(o, 0); o.box.remove(); o.table.style.clipPath = ""; }
    if (held && !held.row.isConnected) { window.kcDeckDrag("cancel"); }  // (its finger's touches went with it)
    if (held && held.over && !held.over.isConnected) { aim(null); }
  };
  function begin(row, side) {
    var r = row.getBoundingClientRect(), table = row.closest("table"), t = table.getBoundingClientRect(), box = el("div");
    box.id = "kd-swipe";
    box.style.top = r.top + scrollY + "px"; box.style.height = r.height + "px";
    (side < 0 ? c.left : c.right).forEach(function (a) {
      var b = el("button", "", svg(a.icon) + "<span></span>"); b.type = "button"; b.style.background = a.colour;
      b.lastChild.textContent = a.text; b.setAttribute("aria-label", a.text);
      b.addEventListener("click", function (e) {
        e.stopPropagation(); shut();
        if (a.key === "study") { pycmd("open:" + row.id); } else { pycmd("kcdk:do:" + a.key + ":" + row.id); }
      });
      box.appendChild(b);
    });
    document.body.appendChild(box);
    table.style.clipPath = "inset(0 round " + getComputedStyle(table).borderRadius + ")";
    return {row: row, table: table, box: box, side: side, x: 0, full: (side < 0 ? c.left : c.right).length * 76,
            left: t.left, right: document.documentElement.clientWidth - t.right};
  }
  // (26 px at the left edge are the swipe back's)
  if (c.swipe) {
    if (window.kcDeckFrom && kcDeckFrom.x > 26) { drag = window.kcDeckFrom; }  // the finger that asked for this
    document.addEventListener("touchstart", function (e) {
      drag = null;
      if (over || e.touches.length !== 1) { return; }
      if (open) {
        if (open.box.contains(e.target)) { return; }
        shut(); eat = Date.now(); return;
      }
      var row = e.target.closest && e.target.closest("tr.deck");
      if (row && row.id && e.touches[0].clientX > 26) {
        drag = {row: row, x: e.touches[0].clientX, y: e.touches[0].clientY, t: Date.now(), o: null};
      }
    }, {passive: true});
    document.addEventListener("touchmove", function (e) {
      if (window.kcHeld) { drag = null; }
      if (!drag) { return; }
      var dx = e.touches[0].clientX - drag.x, dy = e.touches[0].clientY - drag.y;
      if (!drag.o) {
        if (Math.abs(dy) > 10 && Math.abs(dy) > Math.abs(dx)) { drag = null; return; }
        if (Math.abs(dx) < 12 || Math.abs(dx) < 1.4 * Math.abs(dy)) { return; }
        drag.o = begin(drag.row, dx < 0 ? -1 : 1);
        drag.x += dx < 0 ? -12 : 12; dx = e.touches[0].clientX - drag.x;
      }
      var o = drag.o, w = o.side < 0 ? Math.max(0, -dx) : Math.max(0, dx);
      if (w > o.full) { w = o.full + (w - o.full) * .22; }  // (it gives, like a rubber band)
      place(o, o.side * w);
    }, {passive: true});
    var lift = function () {
      var d = drag; drag = null;
      if (!d || !d.o) { return; }
      eat = Date.now();
      var o = d.o, w = Math.abs(o.x), fast = w > 24 && w / Math.max(1, Date.now() - d.t) > .45;
      open = o;
      if (w > o.full * .42 || fast) {
        o.row.classList.add("kd-back"); o.box.classList.add("kd-back"); place(o, o.side * o.full);
        setTimeout(function () { o.row.classList.remove("kd-back"); o.box.classList.remove("kd-back"); }, 310);
      } else { shut(); }
    };
    document.addEventListener("touchend", lift, {passive: true});
    document.addEventListener("touchcancel", lift, {passive: true});
    // the lift after a swipe, or the tap that closed a row, opens nothing
    document.addEventListener("click", function (e) {
      if (Date.now() - eat < 420 && !(e.target.closest && e.target.closest("#kd-swipe, #kd-over"))) { eat = 0; e.preventDefault(); e.stopPropagation(); }
    }, true);
    document.addEventListener("scroll", function () { if (open && !drag) { shut(); } }, {passive: true});
  }
})();
