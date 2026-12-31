// Where the bar is on the page. Settings: bar_region and column_vertical (a stack's height, in %), each with a
// _landscape of its own for a page wider than it is tall, bar_x for a stack dropped in the open, bar_snap; bar_away and
// bar_away_y for the tab of a bar that was swiped off the screen.

const EDGE = 8;  // px of border all round
const REGIONS = ["bottom-right", "bottom-left", "bottom-center", "top-right", "top-left",
                 "top-center", "left-column", "center-column", "right-column", "free-column"];
const LOWEST = 5, HIGHEST = 95;  // a height in %, as the settings keep it
const TAB_END = 100;  // the tab's, for as far down as it goes on a page of any height
const SMALLEST = 9, LARGEST = 28;  // the text size, in px
const ISLAND_HALF = 80;  // px: half the Dynamic Island's length, with room, about the middle of its side
const STRAIGHT_FROM = 48;  // px: from there the screen's side is straight, near enough (its corners are 55 pt)
const TAB_HALF = 28;  // px: half the tab's height

function between(least, value, most) { return Math.max(least, Math.min(most, value)); }
function landscape() { return window.innerWidth > window.innerHeight; }

// The side the Dynamic Island is on: iOS reports the same safe inset on both. Kioku's kit knows it as a turn begins.
function islandSide() {
  if (window.kcSide) return window.kcSide;
  let angle = window.orientation;
  if (typeof angle !== "number" && screen.orientation) angle = screen.orientation.angle;
  return { 90: "left", "-90": "right", 270: "right" }[angle] || "both";
}

// Sets a property only when it changes: a style written again, even the same, makes WebKit work the bar out anew (and
// Kioku's kit look at it).
function put(el, name, value) {
  if (el.style.getPropertyValue(name) !== value) el.style.setProperty(name, value);
}

class Place {
  constructor(bar) {
    this.bar = bar;
    this.font = 0;  // the text size drawn, smaller than the setting's in a stack that wouldn't fit the page
    this.fitFor = null;  // the room it was fitted to
    this.tabSaid = null;  // what Python was told about the tab's height
  }

  // ---- what the settings say
  // landscape has portrait's place until the bar was dropped with the phone sideways
  ownLandscape() { return landscape() && REGIONS.includes(this.bar.conf.bar_region_landscape); }
  region() {
    const conf = this.bar.conf;
    if (this.ownLandscape()) return conf.bar_region_landscape;
    return REGIONS.includes(conf.bar_region) ? conf.bar_region : "bottom-right";
  }
  stacked() { return this.region().includes("column"); }
  heights() {
    const { column_vertical: portrait = 50, column_vertical_landscape: sideways = portrait } = this.bar.conf;
    return { portrait: portrait, landscape: sideways };
  }
  height() { return this.heights()[landscape() ? "landscape" : "portrait"]; }
  across() {
    const conf = this.bar.conf, x = this.ownLandscape() ? conf.bar_x_landscape : conf.bar_x;
    return x == null ? 50 : x;
  }
  // the side whose edge the bar's tab is at, "" while the bar is on the screen
  away() {
    const conf = this.bar.conf;
    return conf && conf.bar_tuck && ["left", "right"].includes(conf.bar_away) ? conf.bar_away : "";
  }

  // ---- the room there is
  // The page less the border and what the screen's edges take, whatever the card holds: a wide picture in an answer
  // would move a bar that kept to the card's own width.
  room() {
    const [left, right] = ["left", "right"].map((s) => this.clearOf(s) ? Math.max(EDGE, this.safe(s)) : EDGE);
    return { left: left, right: window.innerWidth - right, top: this.safe("top"), bottom: window.innerHeight };
  }
  safe(side) { return this.px("--kioku-safe-" + side); }
  px(name) { return parseFloat(getComputedStyle(this.bar.el).getPropertyValue(name)) || 0; }
  // Whether the bar must keep clear of what that side of the screen has. The island is a short pill in the middle of
  // one side: in landscape only a stack at that side, level with it, does.
  clearOf(side) {
    if (!landscape()) return true;
    const island = islandSide();
    if (island === "both") return true;  // not known
    return island === side && this.levelWithIsland(side);
  }
  levelWithIsland(side) {
    if (this.region() !== side + "-column") return false;
    const h = window.innerHeight, half = (this.bar.el.offsetHeight || 100) / 2;
    const y = h * this.fitHeight(this.height(), half) / 100;  // where it is drawn, not where it was dropped
    return Math.abs(y - h / 2) < ISLAND_HALF + half;
  }
  // A stack is centred on its height: moved in just enough for all of it to be inside the border.
  fitHeight(height, half) {
    const lowest = 100 * (half + EDGE) / window.innerHeight;
    return lowest >= 50 ? 50 : between(lowest, height, 100 - lowest);
  }

  // ---- drawing it there
  layOut() {
    const { el, conf } = this.bar, { portrait, landscape: sideways } = this.heights();
    // two heights for a stack, and bar.css takes one by the page's shape: a turn of the phone moves it at once
    put(el, "--rt-vpos", portrait + "%");
    put(el, "--rt-vpos-land", sideways + "%");
    if (this.region() === "free-column") put(el, "--rt-hpos", this.across() + "%");
    if (this.away()) this.placeTab();
    else if (this.stacked()) requestAnimationFrame(() => this.keepOnScreen());
    this.setFont(conf.bar_font_size || 12);
    this.fitFor = null;
  }
  setFont(size) {
    this.font = size;
    put(this.bar.el, "--rt-font", size + "px");
  }
  // how far in from each side
  fitSides() {
    const room = this.room();
    put(this.bar.el, "--rt-l", Math.round(room.left) + "px");
    put(this.bar.el, "--rt-r", Math.round(window.innerWidth - room.right) + "px");
  }
  // all of a stack inside the border, after a turn of the phone, a pinch, a longer bar
  keepOnScreen() {
    const { el, conf } = this.bar;
    if (!el || !conf) return;
    if (this.away()) {
      this.placeTab();
      return;
    }
    if (!this.stacked()) return;
    this.fitFont();
    const half = el.offsetHeight / 2;
    if (!window.innerHeight || !half) return;
    put(el, landscape() ? "--rt-vpos-land" : "--rt-vpos", this.fitHeight(this.height(), half).toFixed(2) + "%");
    if (this.region() === "free-column") {
      const room = this.room(), w = window.innerWidth, wide = el.offsetWidth / 2;
      const least = room.left + wide, most = room.right - wide;
      const x = least > most ? w / 2 : between(least, w * this.across() / 100, most);
      put(el, "--rt-hpos", (100 * x / w).toFixed(2) + "%");
    }
    this.fitSides();  // by its height, now its fields are in
  }
  // A stack taller than the page (pinched large, or many fields, and the phone turned) is drawn at the largest text
  // size that fits. The setting stays: the bar is as large as it was once the page is tall enough again.
  fitFont() {
    const { el, conf } = this.bar, want = conf.bar_font_size || 12, room = window.innerHeight - 2 * EDGE;
    if (this.fitFor === room || room <= 0) return;
    this.setFont(want);
    const tall = el.offsetHeight;
    if (!tall) return;  // hidden
    if (tall > room + 0.5) {
      this.setFont(Math.max(SMALLEST, Math.floor(want * room / tall)));  // all its sizes are in em
      while (this.font > SMALLEST && el.offsetHeight > room + 0.5) this.setFont(this.font - 1);  // (lines round up)
    }
    this.fitFor = room;
  }
  fits() {
    const r = this.bar.el.getBoundingClientRect(), room = this.room();
    return r.width <= room.right - room.left + 0.5 && r.height <= window.innerHeight - 2 * EDGE + 0.5;
  }

  // ---- the tab's middle, in px
  // At the very edge of the screen, so its height keeps it clear of the screen's round corners and, on that side, of
  // the island: from there it goes above or below. Kioku's bars lie over the page's ends, --kc-out-t and --kc-out-b
  // say how far the screen goes on behind them.
  tabAt(side) {
    const h = window.innerHeight, at = this.bar.conf.bar_away_y;
    const over = this.px("--kc-out-t"), under = this.px("--kc-out-b"), notch = this.safe(side);
    const { least, most } = this.tabEnds(side);
    if (least > most) return h / 2;
    if (at === TAB_END) return most;  // also where it is a little level with the island: it isn't at the top then
    const y = between(least, h * (at == null ? 50 : at) / 100, most);
    const middle = (h + under - over) / 2, clear = ISLAND_HALF + TAB_HALF;
    const other = side === "left" ? "right" : "left";
    if (!landscape() || !notch || islandSide() === other || Math.abs(y - middle) >= clear) return y;
    const above = middle - clear, below = middle + clear;
    if (above < least && below > most) return middle - least > most - middle ? least : most;  // as far as it goes
    return below > most || (y < middle && above >= least) ? above : below;
  }
  tabEnds(side) {
    const h = window.innerHeight, top = this.safe("top");
    const corner = (this.safe(side) || top ? STRAIGHT_FROM : 0) + TAB_HALF;
    return { least: Math.max(top + TAB_HALF + EDGE, corner - this.px("--kc-out-t")),
             most: Math.min(h - TAB_HALF - EDGE, h + this.px("--kc-out-b") - corner) };
  }
  // the height to keep for it, in %, by where it is drawn
  tabHeight(side) {
    const y = this.tabAt(side);
    return y > this.tabEnds(side).most - 1 ? TAB_END : Math.round(100 * y / window.innerHeight);
  }
  // Its middle under the finger, at y, or as near to that as it can be: the bottom, or where the island lets it.
  moveTab(y) {
    const conf = this.bar.conf, side = this.away();
    conf.bar_away_y = Math.round(between(LOWEST, 100 * y / window.innerHeight, HIGHEST));
    if (this.tabEnds(side).most - y <= Math.abs(y - this.tabAt(side))) conf.bar_away_y = TAB_END;
    this.placeTab(true);
  }
  placeTab(moving) {
    const side = this.away(), h = window.innerHeight;
    if (!side || !h) return;
    const y = this.tabAt(side), percent = Math.round(100 * y / h);
    put(this.bar.el, "--rt-away-y", y.toFixed(1) + "px");
    // elsewhere than saved (the phone was turned): Kioku's swipe from the edge asks where it is
    const say = Math.abs(percent - this.bar.conf.bar_away_y) > 1 ? String(percent) : "";
    if (moving || say === this.tabSaid) return;
    this.tabSaid = say;
    tell("tab:" + say);
  }

  // ---- where a bar let go at x, y goes (held: how it was held, see bar-touch.js)
  drop(x, y, held) {
    const CORNER = 110, NEAR_END = 60, OPEN = 52;  // px
    const room = this.room(), w = window.innerWidth, h = window.innerHeight;
    const toSide = Math.min(x - room.left, room.right - x), toEnd = Math.min(y - room.top, room.bottom - y);
    const side = x - room.left < room.right - x ? "left" : "right";
    const end = y - room.top < room.bottom - y ? "top" : "bottom";
    const height = Math.round(100 * between(0.08, (y - room.top) / Math.max(1, room.bottom - room.top), 0.92));
    // a corner is a stack pushed all the way into it
    if (Math.hypot(toSide, toEnd) < CORNER || (toSide < CORNER / 2 && toEnd < CORNER / 2)) {
      return { region: side + "-column", height: end === "top" ? 0 : 100, corner: true };
    }
    // one line along the top or bottom only in the middle fifth of the width: it is easily made by mistake
    const fromMiddle = Math.abs(x - (room.left + room.right) / 2);
    if (fromMiddle < (room.right - room.left) / 10 && toEnd < NEAR_END && toEnd < toSide) {
      return { region: end + "-center", height: height };
    }
    if (!this.bar.conf.bar_snap) {  // away from the sides it stays where it is; nearer, it goes to one
      const stack = this.bar.el.classList.contains("rt-col"), left = x - held.dx;
      // (a line becomes a stack about the finger: its own ends say nothing)
      const open = stack ? Math.min(left - room.left, room.right - left - held.w) : toSide - 70;
      if (open > OPEN) {
        const middle = stack ? [left + held.w / 2, y - held.dy + held.h / 2] : [x, y];
        return { region: "free-column", x: Math.round(100 * middle[0] / w),
                 height: Math.round(100 * between(0.05, middle[1] / h, 0.95)) };
      }
    }
    return { region: side + "-column", height: height };
  }
  // The height to keep for a stack dropped there, all of it on the page. Rounded outwards, so that fitHeight() puts it
  // exactly at the border; a corner's is the end itself, so the bar stays in it when its size changes.
  keptHeight(place) {
    if (place.corner) return between(LOWEST, place.height, HIGHEST);
    const room = this.room(), tall = Math.max(1, room.bottom - room.top);
    const half = 100 * (this.bar.el.getBoundingClientRect().height / 2 + EDGE) / tall;
    const height = between(Math.min(50, Math.floor(half)), place.height, Math.max(50, Math.ceil(100 - half)));
    return between(LOWEST, height, HIGHEST);
  }
}
