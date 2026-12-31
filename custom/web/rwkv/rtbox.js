// Where on the answer bar's capsule Remaining Time's box is ("line": across it, "left", "right": at that end, "": not on
// it): in <html data-kc-join>, for the box's own look, and as kc-join: messages, for the answer bar's page. Said only
// when it changes: the box moved, hidden or turned off, the phone turned. It goes by where the add-on puts the box (its
// class and its height), not by where it is drawn once joined, and looks only when the box's class or style changes.
//
// And the columns of the line, with the phone upright (in <html data-kc-cols> and on its row, for rtbox-joined.css): all
// on one line if they fit there, else four columns, or three or two, as even as what is in them allows ("even"); one
// after the other ("free") where those would take more lines than the box had. Worked out once for the figures as they
// are, "0m" and "0:0 PM": in columns a number that changes neither moves anything nor has the page laid out once more.
//
// And how large the names are in it, as large as fits with the most these figures usually say. That is worked out once
// for the figures chosen, so the names don't change their size from card to card.
//
// A figure without a number just now, a dash (RWKV's can come with the answer only), counts as if it had one: the line
// has as many rows on the question as on the answer.
(function () {
  if (window.kcJoin) { return; }
  var may = false, box = null, said = null, stood = "", away = false, asked = false, root = document.documentElement;
  function where() {
    if (!box || away || box.classList.contains("rt-hidden") || box.classList.contains("rt-dragging") || !may) { return ""; }
    var c = box.className;
    if (/rt-r-bottom/.test(c)) { return "line"; }
    var side = /rt-r-(left|right)-column/.exec(c), h = window.innerHeight;
    if (!side || !h) { return ""; }
    var s = box.style, v = (window.innerWidth > h && s.getPropertyValue("--rt-vpos-land")) || s.getPropertyValue("--rt-vpos");
    return h * (1 - parseFloat(v || "50") / 100) - box.offsetHeight / 2 < 14 ? side[1] : "";
  }
  // --- the columns
  var TIGHT = 6, ROOM = 10, APART = 12;  // px between two figures on one line: at least, usually, at most in columns
  var SIZES = [1.083, 1, .917], SMALL = SIZES[2];  // a name to the box's text: 13, 12 and 11 px of the usual 12
  // The most each figure takes in a usual session. The names' size and the columns are made for that: they stay as they
  // are when a time comes to an hour
  var MOST = {
    "Elapsed": "0h 00m", "Left": "0h 00m", "ETA": "00:00 PM", "Total": "0h 00m", "Done": "000", "Cards Left": "000",
    "Pace": "00.0s/card", "Cards/Min": "00.0", "This Card": "00s / ~00s", "Retention": "000%",
    "Retention Today": "000%", "Goal": "000 / 00m ✓", "Today": "0h 00m", "Answers Today": "000", "Streak": "000 days",
    "R": "000%", "Avg R": "000%", "P(Again)": "000%", "Predicted": "000%", "Load": "000 ms", "Queue": "0.0 s"
  };
  var row = null, fields = null, shown = null, made = {}, known = {}, usual = {}, last = {};
  function font() { return document.body.style.getPropertyValue("--rt-font"); }
  function px(v) { return v.toFixed(2) + "px"; }
  function wide(e) { return e.getBoundingClientRect().width; }
  function sum(a) { return a.reduce(function (x, y) { return x + y; }, 0); }
  function name(e) { return e.firstChild.textContent; }
  function dash(e) { return !/\d/.test(e.lastChild.textContent); }
  // the most a figure usually says, without `less` (as HTML)
  function often(e, less) {
    var text = MOST[name(e)];
    if (!text) { return e.lastChild.innerHTML; }
    if (window.rtBar && rtBar.conf && rtBar.conf.clock_24h) { text = text.replace(" PM", ""); }
    return (name(e) === "Predicted" ? '<i class="rt-dot"></i>' : "") + (less ? text.replace(less, "") : text);
  }
  // what it says (as HTML): a dash what it said last, or about what it usually says (a digit less than the most)
  function says(e) {
    if (dash(e)) { return last[name(e)] || often(e, /^0(?=\d)/); }
    return last[name(e)] = e.lastChild.innerHTML;
  }
  // each dash as the number it counts as, while the line is planned; the function returned takes them back
  function filled() {
    var dashes = [].filter.call(fields.children, dash).map(function (e) {
      var was = e.lastChild, full = was.cloneNode(false);
      full.className = "rt-value";
      full.innerHTML = says(e);
      e.replaceChild(full, was);
      return [e, was, full];
    });
    return function () { dashes.forEach(function (d) { d[0].replaceChild(d[1], d[2]); }); };
  }
  function kind(e) { return e.lastChild.textContent.replace(/\d+/g, "0"); }
  // the figures, the strip and the button: those that show
  function items(of) {
    return [].concat([].slice.call(of.firstElementChild.children), [].slice.call(of.children, 1)).filter(wide);
  }
  function dress(of, kind, size) {
    if (kind) { root.setAttribute("data-kc-cols", kind); } else { root.removeAttribute("data-kc-cols"); }
    if (kind) { of.style.setProperty("--kc-name", size + "em"); } else { of.style.removeProperty("--kc-name"); }
  }
  function put(to) {
    var style = row.style, was = shown && shown.plan;
    if (was === to || (was && to && JSON.stringify(was) === JSON.stringify(to))) { return; }
    [["--kc-x", "at"], ["--kc-w", "held"]].forEach(function (of) {
      (was ? was[of[1]] : []).forEach(function (_v, n) { style.removeProperty(of[0] + (n + 1)); });
      (to ? to[of[1]] : []).forEach(function (v, n) { style.setProperty(of[0] + (n + 1), px(v)); });
    });
    style.gridTemplateColumns = to ? to.columns : "";
    [].slice.call(row.children, 1).forEach(function (e, i) {
      e.style.marginLeft = to && to.rest[i] !== undefined ? px(to.rest[i]) : "";
      e.style.gridColumnStart = to && to.last && e.classList.contains("rt-btn") ? to.last : "";
    });
    dress(row, to && to.kind, to && to.size);
  }
  function lines(all) {
    var at = {};
    all.forEach(function (e) { var r = e.getBoundingClientRect(); at[Math.round((r.top + r.bottom) / 2 / 4)] = 1; });
    return Object.keys(at).length;
  }
  // the columns' widths for contents so wide: `space` shared out as evenly as they allow
  function share(needs, space) {
    var open = needs.length;
    needs.slice().sort(function (a, b) { return b - a; }).forEach(function (w) {
      if (open && w > space / open) { space -= w; open -= 1; }
    });
    return needs.map(function (w) { return open ? Math.max(w, space / open) : w; });
  }
  // Where things so wide stand (`end`: which one is the button, always in the last column): on one line if there is
  // `tight` between them, else in four columns, three or two, on `most` lines at most. null: they don't fit so
  function stand(needs, end, space, most, tight) {
    var n = needs.length, free = space - sum(needs), gap = APART, column, c;
    if (free >= tight * (n - 1)) {
      gap = Math.max(free / (n + 1), Math.min(APART, n > 1 ? free / (n - 1) : 0));
      return {lines: 1, count: n, last: 0, gap: gap, lead: (free - gap * (n - 1)) / 2,
              widths: needs.map(function (w) { return w + gap; })};
    }
    for (c = 4; c > 1; c--) {
      column = [];
      needs.forEach(function (w, i) { var j = i === end ? c - 1 : i % c; column[j] = Math.max(column[j] || 0, w); });
      gap = Math.min(APART, (space - sum(column)) / (c - 1));
      if (gap >= TIGHT && Math.ceil(n / c) <= most) {
        column = column.map(function (w) { return w + gap; });
        return {lines: Math.ceil(n / c), count: c, last: c, gap: gap, lead: 0, widths: share(column, space + gap)};
      }
    }
    return null;
  }
  function button(all) { return all.length && all[all.length - 1].classList.contains("rt-btn") ? all.length - 1 : -1; }
  // what this row has room for (`space`), its lines as the add-on has them (`own`), and the fewest it needs with the
  // smallest names: larger ones are not to take more
  function room(of) {
    var all = items(of), css, space, own, most, to;
    dress(of);
    own = lines(all);
    dress(of, "free", SMALL);
    most = Math.min(own, lines(all));
    dress(of, "even", SMALL);
    css = getComputedStyle(of);
    space = of.clientWidth - parseFloat(css.paddingLeft) - parseFloat(css.paddingRight);
    to = stand(all.map(wide), button(all), space, most, ROOM);
    return {space: space, own: own, most: to ? to.lines : most};
  }
  // The names' size for these figures (`from`, in SIZES): the largest that takes no more lines, with the most they take
  // and with a digit less. And how wide each is with the most. Measured once, on a copy nobody sees
  function usually(space) {
    var h24 = !!(window.rtBar && rtBar.conf && rtBar.conf.clock_24h);
    var key = [space, font(), h24, items(row).length].concat([].map.call(fields.children, name)).join("|");
    if (usual[key]) { return usual[key]; }
    var copy = row.cloneNode(true), end = button(items(row)), from = 0;
    function measured(less) {
      [].forEach.call(copy.firstElementChild.children, function (e) {
        e.lastChild.className = "rt-value";
        e.lastChild.innerHTML = often(e, less);
      });
      var most = room(copy).most;
      return SIZES.map(function (size) {
        dress(copy, "even", size);
        var needs = items(copy).map(wide);
        return {needs: needs, kinds: items(copy).map(kind), fit: !!stand(needs, end, space, most, TIGHT), lines: most};
      });
    }
    copy.style.cssText = "position: absolute; left: 0; right: 0; visibility: hidden";
    box.appendChild(copy);
    var less = measured(/^0h |^0(?=\d)/), most = measured(), least = most[SIZES.length - 1].needs;
    // (figures that come to a second line in a session do so no sooner than with the smallest names)
    var spare = less[0].lines === 1 && most[0].lines > 1 ? (ROOM - TIGHT) * (least.length - 1) : 1e4;
    while (from < SIZES.length - 1 &&
           !(most[from].fit && less[from].fit && sum(most[from].needs) - sum(least) <= spare)) { from += 1; }
    dress(copy);
    box.removeChild(copy);
    return usual[key] = {from: from, most: most};
  }
  // how they stand (kind "": as the add-on has them)
  function plan() {
    var count = fields.children.length, all = items(row), end = button(all), i, needs, to, still;
    if (!count) { return null; }
    var has = room(row), space = has.space, most = has.most, best = usually(space);
    function need(e, at) {
      var usually = best.most[i], what = [i, font(), name(e), kind(e)].join("|"), w = wide(e);
      if (at >= count) { return w; }
      if (kind(e) === usually.kinds[at]) { return Math.max(w, usually.needs[at]); }  // (the place of its most digits)
      return known[what] = known[what] || w;
    }
    for (i = best.from; i < SIZES.length && !to; i++) {
      dress(row, "even", SIZES[i]);
      needs = all.map(need);
      to = stand(needs, end, space, most, TIGHT);
      still = stand(needs.map(function (w, n) { return Math.max(w, best.most[i].needs[n]); }), end, space, most, TIGHT);
      if (still && still.lines <= to.lines) { to = still; }
    }
    if (best.from !== i - 1) { best.from = i - 1; made = {}; }  // (names once smaller stay so, whatever comes)
    if (!to) { to = stand(needs = all.map(wide), end, space, most, TIGHT); }  // (no place to spare for more digits)
    if (!to) {
      dress(row, "free", SMALL);
      var how = lines(all) <= has.own ? "free" : "";
      dress(row, how, SMALL);
      return {kind: how, size: SMALL, columns: "", at: [], held: all.slice(0, count).map(wide), rest: [], last: 0};
    }
    var at = needs.map(function (w, n) {
      var j = n === end ? to.count - 1 : n % to.count;
      return (to.widths[j] - to.gap - w) / 2 + (j ? 0 : to.lead);
    });
    var columns = to.widths.map(function (w, j) {
      return px(w + (j ? 0 : to.lead) - (j === to.count - 1 ? to.gap : 0));
    });
    var rest = [].slice.call(row.children, 1).map(function (e) { return at[all.indexOf(e)]; });
    return {kind: "even", size: SIZES[i - 1], columns: columns.join(" "), at: at.slice(0, count), held: [], rest: rest,
            last: to.last};
  }
  // is each figure clear of the next one? (a number has a digit more than when they were placed)
  function clear() {
    var all = items(row).map(function (e) { return e.getBoundingClientRect(); }), end = row.getBoundingClientRect().right - 6;
    return all.every(function (r, i) {
      var next = all[i + 1];
      return r.right <= (next && next.top < r.bottom && next.left > r.left ? next.left - 4 : end);
    });
  }
  // (one after the other they break into lines by their widths: each keeps the one of the longest number it had)
  function hold() {
    var to = Object.assign({}, shown.plan, {held: [].map.call(fields.children, wide)});
    put(to);
    shown.plan = to;
  }
  function show(kind) {
    if (!made[kind]) {
      put(null);
      shown = null;
      var to, back = filled();
      try { to = plan(); } finally { back(); }
      dress(row);
      made[kind] = {plan: to, digits: ""};
    }
    put(made[kind].plan);
    shown = made[kind];
  }
  function arrange() {
    if (!row) { return; }
    if (said !== "line" || innerWidth > innerHeight) {
      if (shown) { put(null); shown = null; }
      return;
    }
    var text = [].map.call(fields.children, function (e) { return name(e) + says(e); }).join("").replace(/<[^>]*>/g, "");
    var digits = text.replace(/\d/g, "0");
    var kind = [innerWidth, font(), text.replace(/\d+/g, "0")].join("|");
    if (shown && shown === made[kind] && shown.digits === digits) { return; }
    show(kind);
    if (shown.digits !== digits && shown.plan) {
      if (shown.plan.kind !== "even") { hold(); } else if (!clear()) {
        made = {}; known = {};
        show(kind);
      }
    }
    shown.digits = digits;
  }
  // Kioku's messages over the card stand clear of it (undotoast.js), before one of them has looked where it is
  function messages() {
    var at = box.className + box.offsetHeight;
    if (at !== stood && window.kcUndoClear) { stood = at; kcUndoClear(); }
  }
  function look() {
    asked = false;
    // (not drawn yet: the bar has what is coming, rtbox._coming)
    if (!box && said === null) { return; }
    var now = where();
    if (now === said) { arrange(); messages(); return; }
    said = now;
    if (now) { root.setAttribute("data-kc-join", now); } else { root.removeAttribute("data-kc-join"); }
    arrange();
    pycmd("kc-join:" + now);
    messages();
  }
  function soon() { if (!asked) { asked = true; requestAnimationFrame(look); } }
  function find() {
    box = document.querySelector(".rt-bar.rt-fixed");
    if (!box) { return false; }
    row = box.querySelector(".rt-row");
    fields = box.querySelector(".rt-fields");
    if (!fields || row.firstElementChild !== fields) { row = null; }
    if (row) { new MutationObserver(arrange).observe(fields, {childList: true}); }
    new MutationObserver(soon).observe(box, {attributes: true, attributeFilter: ["class", "style"]});
    if (window.ResizeObserver) { new ResizeObserver(soon).observe(box); }
    look();
    return true;
  }
  window.kcJoin = function (m) {  // (the settings: the button may have come or gone)
    may = m;
    if (shown) { put(null); }
    made = {}; known = {}; usual = {}; last = {}; shown = null;
    soon();
  };
  window.kcJoinAway = function (gone) { if (gone !== away) { away = gone; look(); } };
  window.addEventListener("resize", soon);
  new MutationObserver(soon).observe(root, {attributes: true, attributeFilter: ["class"]});
  if (!find()) {
    var seen = new MutationObserver(function () { if (find()) { seen.disconnect(); } });
    seen.observe(document.body, {childList: true});
  }
})();
