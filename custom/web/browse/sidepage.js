// The rows of Browse's sidebar (sidepage.py). A row comes as [number, flags, icon, name, its rows if it is open].
(function () {
  "use strict";
  const HAS = __HAS__, OPEN = __OPEN__, TOP = __TOP__, SEARCHES = __SEARCHES__;  // the flags: what a row is
  const LOT = 200;  // so many rows to a box that WebKit lays out only when it is near the screen
  const IN = 11;  // a row in another, further to the right by this
  const root = document.documentElement;
  let cur = 0, field = false, turns = 0;  // the chosen row; whether the keyboard is up; rows turned here so far

  function send(what, id, v) {
    pycmd("kcs:" + JSON.stringify({ do: what, id: id || 0, v: v === undefined ? null : v }));
  }
  window.addEventListener("error", function (e) {
    try { send("error", 0, String(e.message) + " @" + e.lineno); } catch (_) {}
  });
  function el(tag, cls) { const e = document.createElement(tag); if (cls) { e.className = cls; } return e; }

  // the rows -------------------------------------------------------------------------------------------------
  // a list: every row, or the ones with what was typed
  function list(id) {
    const sc = document.getElementById(id), all = sc.querySelector(".all");
    return { sc: sc, all: all, nodes: {}, top: { box: all, kids: null, deep: -1 }, words: "", x: 0 };
  }
  const every = list("every"), found = list("found");
  let now = every;

  function name(l, n, text) {
    const at = l.words ? text.toLowerCase().replace(/_/g, " ").indexOf(l.words) : -1;
    if (at < 0) { n.text.textContent = text; return; }
    const m = el("mark");
    m.textContent = text.slice(at, at + l.words.length);
    n.text.replaceChildren(text.slice(0, at), m, text.slice(at + l.words.length));
  }
  function paint(l, n, d) {
    const f = d[1], r = n.row, had = n.d;
    if (!had || had[1] !== f) {
      r.className = "r" + (f & TOP ? " top" : "") + (f & HAS ? "" : " leaf") + (d[0] === cur ? " cur" : "");
      if (f & HAS) { r.setAttribute("aria-expanded", !!(f & OPEN)); } else { r.removeAttribute("aria-expanded"); }
    }
    if (!had || had[2] !== d[2]) { n.icon.className = d[2] < 0 ? "i none" : "i i" + d[2]; }
    if (!had || had[3] !== d[3] || n.words !== l.words) { name(l, n, d[3]); n.words = l.words; }
    n.d = d;
    n.open = !!(f & OPEN);
    n.e.classList.toggle("open", n.open);
  }
  function make(l, d, deep) {
    const n = {
      e: el("div", "n"), row: el("div", "r"), icon: el("i", "i none"), text: el("span"),
      box: null, kids: null, deep: deep, d: null
    };
    n.row.dataset.id = d[0];
    n.row.style.paddingLeft = (6 + deep * IN) + "px";
    n.row.setAttribute("role", "treeitem");
    n.row.setAttribute("aria-level", deep + 1);
    n.row.append(el("i", "a"), n.icon, n.text);
    n.e.append(n.row);
    l.nodes[d[0]] = n;
    return n;
  }
  function drop(l, n) {
    if (n.kids) { n.kids.forEach(function (k) { drop(l, k); }); }
    delete l.nodes[n.d[0]];
  }
  function empty(l, n) {  // closed: its rows are sent again when it opens
    n.kids.forEach(function (k) { drop(l, k); });
    n.kids = null;
    n.box.remove();
    n.box = null;
  }
  // the rows in a row, or in the list: those that are there already stay as they are, and where
  function fill(l, p, rows) {
    let box = p.box;
    if (!box) {
      box = p.box = el("div", "k");
      box.setAttribute("role", "group");
      p.e.append(box);
    }
    const stay = new Set(rows.map(function (d) { return d[0]; })), have = {}, kids = [], lots = rows.length > LOT;
    (p.kids || []).forEach(function (n) {
      if (stay.has(n.d[0])) { have[n.d[0]] = n; } else { n.e.remove(); drop(l, n); }
    });
    if (lots) {
      box.textContent = "";
    } else {
      box.querySelectorAll(":scope > .lot").forEach(function (lot) { lot.replaceWith(...lot.childNodes); });
    }
    let into = box, next = box.firstChild;
    rows.forEach(function (d, i) {
      const n = have[d[0]] || make(l, d, p.deep + 1);
      paint(l, n, d);
      if (d[4]) { fill(l, n, d[4]); } else if (n.kids && !n.open) { empty(l, n); }
      if (n.box) { n.box.classList.toggle("shut", !n.open); }
      if (lots) {
        if (i % LOT === 0) { into = el("div", "lot"); box.append(into); }
        into.append(n.e);
      } else if (n.e === next) {
        next = next.nextSibling;
      } else {
        box.insertBefore(n.e, next);
      }
      kids.push(n);
    });
    p.kids = kids;
  }
  function mark(id) {
    if (cur === id) { return; }
    [every, found].forEach(function (l) {
      const a = l.nodes[cur], b = l.nodes[id];
      if (a) { a.row.classList.remove("cur"); a.row.removeAttribute("aria-selected"); }
      if (b) { b.row.classList.add("cur"); b.row.setAttribute("aria-selected", "true"); }
    });
    cur = id;
  }
  function swing(n) {  // its arrow
    n.open = !n.open;
    n.e.classList.toggle("open", n.open);
    n.row.setAttribute("aria-expanded", n.open);
    n.d = [n.d[0], n.d[1] ^ OPEN, n.d[2], n.d[3]];
    if (n.box) { n.box.classList.toggle("shut", !n.open); }
    settle();
    turns += 1;
    send("open", n.d[0], [n.open, turns]);
  }

  // sideways -------------------------------------------------------------------------------------------------
  // (iOS would move the rows for any swipe nearer to level than to upright; here only a finger that goes clearly sideways
  // from its start does, only as far as the names in sight need, and not at all when they all fit)
  let run = 0, rest = 0;
  function put(l, x) { if (x !== l.x) { l.x = x; l.all.style.transform = x ? "translateX(" + -x + "px)" : ""; } }
  // how far the names in sight go on past the edge
  function need() {
    const wide = now.sc.clientWidth, high = now.sc.clientHeight;
    let far = 0, last = null;
    for (let y = 1; y < high; y += 16) {
      const e = document.elementFromPoint(wide / 2, y), r = e && e.closest(".r");
      if (r && r !== last) { last = r; far = Math.max(far, r.lastChild.getBoundingClientRect().right); }
    }
    return Math.max(0, Math.ceil(far + now.x + 14 - wide));
  }
  function glide(to) {
    const l = now, from = l.x;
    let begun = 0;
    cancelAnimationFrame(run);
    if (Math.abs(to - from) < 1 || matchMedia("(prefers-reduced-motion: reduce)").matches) { put(l, to); return; }
    run = requestAnimationFrame(function step(t) {
      begun = begun || t;
      const p = Math.min(1, (t - begun) / 240);
      put(l, from + (to - from) * (1 - Math.pow(1 - p, 3)));
      if (p < 1) { run = requestAnimationFrame(step); }
    });
  }
  // (moved over, and nothing in sight needs that any more: back, once the list stands still)
  function settle() {
    clearTimeout(rest);
    rest = now.x ? setTimeout(function () {
      const far = now.x && !at ? need() : now.x;
      if (far < now.x) { glide(far); }
    }, 180) : 0;
  }
  window.addEventListener("resize", settle);

  // a finger -------------------------------------------------------------------------------------------------
  let lit = null, wait = 0;  // the row that is shaded under it, or is about to be
  let hold = 0, held = false;  // the menu's timer; whether the menu came
  let at = null;  // where it came down
  let way = 0;  // 0: it isn't known yet where it goes, 1: sideways, -1: anywhere else
  let side = null, slid = false;  // what a sideways one moves; whether it did
  function unlit(late) {
    clearTimeout(wait);
    if (!lit) { return; }
    const dark = lit.classList;
    lit = null;
    if (late) { setTimeout(function () { dark.remove("hl"); }, 90); } else { dark.remove("hl"); }
  }
  function still() { clearTimeout(hold); hold = 0; }
  function node(e) { const r = e.target.closest && e.target.closest(".r"); return r ? now.nodes[r.dataset.id] : null; }
  function hear(what, fn) { document.addEventListener(what, fn, { passive: true, capture: what === "scroll" }); }
  hear("touchstart", function (e) {
    unlit(); still();
    held = slid = false;
    side = null;
    cancelAnimationFrame(run);
    if (field) { field = false; send("rest"); }
    const n = node(e), t = e.touches[0];
    way = e.touches.length > 1 ? -1 : 0;
    if (way) { return; }
    at = [t.clientX, t.clientY, now.sc.scrollTop];
    if (!n) { return; }
    wait = setTimeout(function () { lit = n.row; lit.classList.add("hl"); }, 70);
    hold = setTimeout(function () {
      hold = 0;
      held = true;
      way = -1;
      unlit();
      mark(n.d[0]);
      send("hold", n.d[0]);
    }, 500);
  });
  hear("touchmove", function (e) {
    if (!at) { return; }
    const t = e.touches[0], x = t.clientX, dx = Math.abs(x - at[0]), dy = Math.abs(t.clientY - at[1]);
    if (dx > 8 || dy > 8) { unlit(); still(); }
    if (!way && Math.max(dx, dy) > 12) {
      way = dx > 2.2 * dy ? 1 : -1;
      const far = way > 0 ? Math.max(need(), now.x) : 0;
      if (far) { side = { l: now, x: now.x, from: x, far: far, last: x, at: e.timeStamp, v: 0 }; slid = true; }
    }
    if (!side) { return; }
    if (e.timeStamp > side.at) {
      side.v = .6 * (side.last - x) / (e.timeStamp - side.at) + .4 * side.v;
      side.last = x;
      side.at = e.timeStamp;
    }
    put(side.l, Math.max(0, Math.min(side.far, side.x + side.from - x)));
  });
  function lift(e) {
    still();
    at = null;
    if (side) {
      const v = e.timeStamp - side.at < 60 ? side.v : 0;  // (px a ms; a finger that stopped first leaves them there)
      glide(Math.max(0, Math.min(side.far, side.l.x + v * 130)));
      side = null;
    }
    settle();
  }
  hear("touchend", function (e) { unlit(true); lift(e); });
  hear("touchcancel", function (e) { unlit(); lift(e); });
  hear("scroll", function () {
    unlit(); still(); settle();
    // (iOS scrolls: for good, as far as this finger goes)
    if (at && !way && Math.abs(now.sc.scrollTop - at[2]) > 3) { way = -1; }
  });
  document.addEventListener("contextmenu", function (e) { e.preventDefault(); });
  document.addEventListener("click", function (e) {
    const n = node(e);
    if (held || slid) { held = slid = false; return; }
    if (!n) { return; }
    // (its arrow's part goes to the middle of its icon)
    const f = n.d[1], arrow = e.clientX < (n.d[2] < 0 ? n.text : n.icon).getBoundingClientRect().left + 9;
    if (f & HAS && (arrow || !(f & SEARCHES))) { swing(n); return; }
    if (f & SEARCHES) { mark(n.d[0]); send("tap", n.d[0]); }
  });

  // its first rows are drawn: two frames after they came, once it is in a window (iOS draws nothing before) ------------
  let come = false, drawn = false;
  function draw() {
    if (!come || drawn || document.hidden) { return; }
    drawn = true;
    requestAnimationFrame(function () { requestAnimationFrame(function () { send("drawn"); }); });
  }
  document.addEventListener("visibilitychange", draw);

  // what Kioku says ------------------------------------------------------------------------------------------
  function icons(css) { document.getElementById("icons").textContent = css; }
  window.kcs = {
    look: function (v, css) {
      Object.keys(v).forEach(function (k) { root.style.setProperty("--" + k, v[k]); });
      icons(css);
    },
    icons: icons,
    here: function (n) { send("shown", 0, n); },
    // (seen: how many of the rows turned here it knows of. Not all: what it says is old, and it is asked again)
    show: function (rows, id, n, seen) {
      if (seen < turns) { send("again"); } else { fill(every, every.top, rows); mark(id); }
      settle();
      send("shown", 0, n);
      come = true;
      draw();
    },
    kids: function (id, rows, typed) {
      const l = typed ? found : every, n = l.nodes[id];
      if (!n) { return; }
      fill(l, n, rows);
      n.box.classList.toggle("shut", !n.open);
    },
    // a row that was found, in its place in the whole list
    reveal: function (id) {
      const n = every.nodes[id];
      if (n) { every.sc.scrollTop += n.row.getBoundingClientRect().top - every.sc.clientHeight * .35; }
    },
    // the rows with these words, and what to say under them; null: nothing is typed any more
    found: function (words, rows, more) {
      const was = now, fresh = words !== found.words;
      now = words === null ? every : found;
      if (words !== null) {
        found.words = words;
        fill(found, found.top, rows);
        const note = found.sc.querySelector(".note");
        note.className = "note" + (rows.length ? "" : " none");
        note.textContent = more;
        note.style.display = more ? "" : "none";
        if (fresh) { found.sc.scrollTop = 0; put(found, 0); }
      } else if (found.top.kids) {
        found.top.kids.forEach(function (k) { drop(found, k); });
        found.top.kids = null;
        found.all.textContent = "";
        found.words = "";
      }
      if (was !== now) { was.sc.classList.add("off"); now.sc.classList.remove("off"); }
    },
    field: function (on, room) { field = on; root.style.setProperty("--kb", (on ? room : 0) + "px"); }
  };
  (function ready() { if (typeof pycmd === "function") { send("ready"); } else { setTimeout(ready, 30); } })();
})();
