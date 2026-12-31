// The heat map (heatmap.py): its card's days drawn from the numbers in it, other years, and the day that is picked. kcHeat draws
// the card there is; inplace.js calls it for one that is put in later, and the year and the day picked stay.
(function () {
  var DAY = 864e5, SPAN = __SPAN__, FIRST = __FIRST__, DUE = __DUE__;
  var MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" "), WEEK = "Sun Mon Tue Wed Thu Fri Sat".split(" ");
  var STEP = 10, SIDE = 8.6, ROUND = 1.5;  // a day's square in the drawing's own units
  var NARROW = 11;  // px a week needs for a finger to find its days: else a year is drawn in two halves
  var NAME = 30;  // px a month's name needs
  var away = 0, picked = null, wide = 0, card, map, done, due, today, levels;

  // days are numbers since 1970, as in the card
  function date(day) { return new Date(day * DAY); }
  function number(year, month) { return Date.UTC(year, month, 1) / DAY; }
  function count(day) { return day > today ? due[day - today] || 0 : done[done.length - 1 - today + day] || 0; }
  function column(day, start) { return Math.floor((day - start + (date(start).getUTCDay() - FIRST + 7) % 7) / 7); }
  function row(day) { return (date(day).getUTCDay() - FIRST + 7) % 7; }
  function level(day) {
    var n = count(day);
    return !n ? 0 : 1 + levels.filter(function (l) { return n > l; }).length;
  }

  // [the first day, the day after the last one] of what is shown, `by` steps from now
  function span(by) {
    var now = date(today), y = now.getUTCFullYear(), m = now.getUTCMonth();
    if (SPAN === "year") { return [number(y + by, 0), number(y + by + 1, 0)]; }
    m += 6 * by - (DUE ? 4 : 5);
    return [number(y, m), number(y, m + 6)];
  }
  function title(a, b) {
    if (SPAN === "year") { return "" + date(a).getUTCFullYear(); }
    a = date(a); b = date(b - 1);
    var same = a.getUTCFullYear() === b.getUTCFullYear();
    return MONTHS[a.getUTCMonth()] + (same ? "" : "\u00a0" + a.getUTCFullYear()) + "\u00a0– " + MONTHS[b.getUTCMonth()] + "\u00a0" + b.getUTCFullYear();
  }

  function square(day, start) {
    var x = column(day, start) * STEP + ROUND, y = row(day) * STEP + ROUND, s = SIDE - 2 * ROUND;
    return "M" + x + " " + y + "h" + s + "v" + s + "h-" + s + "z";
  }
  function ring(name, day, start) {
    return '<rect class="' + name + '" x="' + (column(day, start) * STEP - .3) + '" y="' + (row(day) * STEP - .3) + '" width="' + (SIDE + .6) +
      '" height="' + (SIDE + .6) + '"/>';
  }
  function part(a, b, columns, apart) {
    var paths = {}, names = "", day, last = -9;
    for (day = a; day < b; day++) {
      var kind = (day > today && count(day) ? "d" : "h") + level(day);
      paths[kind] = (paths[kind] || "") + square(day, a);
      if (date(day).getUTCDate() === 1) {
        var at = column(day, a) + (row(day) ? 1 : 0);  // (over the first week that is all the month's)
        if (at - last >= apart) { names += '<span style="left:' + (100 * at / columns).toFixed(2) + '%">' + MONTHS[date(day).getUTCMonth()] + "</span>"; last = at; }
      }
    }
    return '<div><div class="kc-months">' + names + '</div><svg viewBox="0 0 ' + (columns * STEP - STEP + SIDE) + " " + (6 * STEP + SIDE) +
      '" data-from="' + a + '" data-to="' + b + '">' + Object.keys(paths).map(function (k) {
        return '<path class="' + k + '" d="' + paths[k] + '"/>'; }).join("") +
      (a <= today && today < b ? ring("kc-today", today, a) : "") + "</svg></div>";
  }

  // in which parts it is drawn at this width, and how many weeks are between two months' names at least
  function layout(shown) {
    var room = wide || map.clientWidth || innerWidth - 64, year = date(shown[0]).getUTCFullYear();
    var parts = SPAN === "year" && room / 53 < NARROW ? [[shown[0], number(year, 6)], [number(year, 6), shown[1]]] : [shown];
    var columns = Math.max.apply(null, parts.map(function (p) { return column(p[1] - 1, p[0]) + 1; }));
    return {parts: parts, columns: columns, apart: Math.max(3, Math.ceil(NAME * columns / room))};
  }
  function same(a, b) { return a.parts.length === b.parts.length && a.apart === b.apart; }

  function chevron(d) { return '<svg viewBox="0 0 11 18"><path d="' + d + '"/></svg>'; }
  function build() {  // (what has the focus, or is read out as it changes, stays from one year to the next)
    map.innerHTML = '<header class="kc-' + SPAN + '"><h2 aria-live="polite"></h2><button data-go="0">Today</button><button data-go="-1" aria-label="Earlier">' +
      chevron("M9 2L2 9l7 7") + '</button><button data-go="1" aria-label="Later">' + chevron("M2 2l7 7-7 7") +
      '</button></header><div class="kc-days" role="img"></div><div class="kc-line" aria-live="polite"></div>';
  }
  function draw() {
    from = null;  // (the days the finger was on are gone)
    var shown = span(away), l = map.kcLayout = layout(shown), first = today - done.length + 1, last = today + due.length - 1;
    var go = function (by) { return map.querySelector('[data-go="' + by + '"]'); }, days = map.querySelector(".kc-days");
    map.querySelector("h2").textContent = title(shown[0], shown[1]);
    go(0).disabled = !away;  // (it keeps its place unseen: the arrows stay where they are)
    go(-1).disabled = shown[0] <= first;
    go(1).disabled = shown[1] > Math.max(last, today);
    days.innerHTML = l.parts.map(function (p) { return part(p[0], p[1], l.columns, l.apart); }).join("");
    days.setAttribute("aria-label", summary(shown));
    pick(picked !== null && picked >= shown[0] && picked < shown[1] ? picked : null);
  }

  function many(n, one) { return n.toLocaleString("en") + " " + one + (n === 1 ? "" : "s"); }
  function summary(shown) {
    var days = 0, all = 0, ahead = 0;
    for (var day = shown[0]; day < shown[1]; day++) {
      if (day > today) { ahead += count(day); } else { all += count(day); days += count(day) ? 1 : 0; }
    }
    var said = [shown[0] <= today ? many(all, "review") + " on " + many(days, "day") : "", ahead ? many(ahead, "card") + " due" : ""];
    return title(shown[0], shown[1]) + ": " + (said.filter(Boolean).join(", ") || "no cards due");
  }

  function pick(day) {
    picked = day;
    map.querySelectorAll(".kc-picked").forEach(function (r) { r.remove(); });
    var line = map.querySelector(".kc-line"), html = "";
    if (day === null) {
      for (var i = 1; i < 6; i++) { html += '<i class="h' + i + '"></i>'; }
      html = '<span class="kc-scale">Less' + html + "More</span>" +
        (DUE ? '<span><i class="d3"></i>Cards Due</span>' : "");
    } else {
      map.querySelectorAll(".kc-days svg").forEach(function (s) {
        if (+s.dataset.from <= day && day < +s.dataset.to) { s.insertAdjacentHTML("beforeend", ring("kc-picked", day, +s.dataset.from)); }
      });
      var n = count(day), d = date(day);  // (its year is in the title)
      html = "<span><b>" + (day > today ? (n ? n.toLocaleString("en") : "None") + " due" : n ? many(n, "review") : "No reviews") + "</b>" +
        (day === today ? "Today" : WEEK[d.getUTCDay()] + ", " + MONTHS[d.getUTCMonth()] + " " + d.getUTCDate()) + "</span>" +
        (n ? '<button data-cards="' + (day > today ? "due:" : "rated:") + (day - today) + '">Show Cards</button>' : "");
    }
    line.innerHTML = html;
  }

  function nearest(y) {  // of the two halves of a year, the one a finger is on
    return [].reduce.call(map.querySelectorAll(".kc-days svg"), function (a, b) {
      return a.getBoundingClientRect().bottom + b.getBoundingClientRect().top < 2 * y ? b : a;
    });
  }
  // the day at a point, or the nearest one there is
  function under(svg, x, y) {
    var box = svg.getBoundingClientRect(), a = +svg.dataset.from, b = +svg.dataset.to, unit = svg.viewBox.baseVal.width / box.width;
    var down = Math.max(0, Math.min(6, Math.floor((y - box.top) * unit / STEP)));
    var week = Math.max(0, Math.min(column(b - 1, a), Math.floor((x - box.left) * unit / STEP) || 0)), day = a - row(a) + 7 * week + down;
    return day < a ? day + 7 : day >= b ? day - 7 : day;
  }

  var from = null, slid = false;  // the finger that is down on the days, and whether it goes along them
  function down(e) {
    if (!e.isPrimary) { return; }  // (a second finger: the first reads on)
    from = e.target.closest(".kc-days svg") ? {x: e.clientX, y: e.clientY, was: picked} : null;
    slid = window.kcAlong = false;
  }
  function move(e) {
    if (!from || !e.isPrimary) { return; }
    var x = Math.abs(e.clientX - from.x);
    if (!slid && (x < 8 || x <= Math.abs(e.clientY - from.y))) { return; }  // (up or down: the page scrolls)
    slid = window.kcAlong = true;  // (pull.js: not a pull)
    var day = under(nearest(e.clientY), e.clientX, e.clientY);
    if (day !== picked) { pick(day); }
  }
  function up(e) {
    if (!e.isPrimary) { return; }
    if (from && slid && e.type === "pointercancel") { pick(from.was); }  // (the page scrolls after all)
    from = null;
    window.kcAlong = false;
  }
  function click(e) {
    var button = e.target.closest("button"), svg = e.target.closest(".kc-days svg");
    if (button && button.dataset.go) {
      away = +button.dataset.go ? away + +button.dataset.go : 0;
      picked = null;
      draw();
    } else if (button) {
      pycmd("kcheat:" + button.dataset.cards);
    } else if (svg && !slid) {
      var day = under(svg, e.clientX, e.clientY);
      pick(day === picked ? null : day);
    }
  }

  // its width, without asking for a layout while the page is being changed: that would move a page that is scrolled down
  var sizes = new ResizeObserver(function (seen) {
    var room = seen[seen.length - 1].contentRect.width;
    if (!room || room === wide) { return; }  // (0: a search hides it)
    wide = room;
    if (!same(layout(span(away)), map.kcLayout)) { requestAnimationFrame(draw); }
  });

  function numbers(text) { return text ? text.split(",").map(Number) : []; }
  window.kcHeat = function () {
    var there = document.getElementById("kc-heat");
    if (!there || there === card) { return; }
    card = there; map = card.querySelector(".kc-heat-map");
    done = numbers(card.dataset.done); due = numbers(card.dataset.due); today = +card.dataset.today;
    var usual = Math.max(20, +card.dataset.average);
    levels = [.35, .75, 1.25, 2].map(function (part) { return part * usual; });
    map.addEventListener("pointerdown", down); map.addEventListener("pointermove", move);
    map.addEventListener("click", click);
    build();
    draw();
    sizes.disconnect(); sizes.observe(map);
  };
  window.addEventListener("pointerup", up); window.addEventListener("pointercancel", up);
})();
