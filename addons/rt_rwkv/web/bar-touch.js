// The bar under a finger or the mouse: dragged to another place, pinched to another size, thrown off the screen's side
// (setting bar_tuck) and pulled back in by its tab. Python hears of each once it is over (barplace.py) and keeps it.

const DRAG_FROM = 8;  // px moved before it is a drag and not a tap
const HOLD_MS = 3000;  // how long a size or side set here holds against updates that were made before Python had it

function tell(message) {
  if (window.pycmd) window.pycmd("rt_rwkv:" + message);
}
function pointOf(event) {
  const touch = event.touches ? event.touches[0] || event.changedTouches[0] : event;
  return [touch.clientX, touch.clientY];
}
function still() { return window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches; }

// One finger, or the mouse, from its press on the element to its release wherever that is.
function follow(element, { start, move, end }) {
  element.addEventListener("touchstart", start, { passive: true });
  element.addEventListener("touchmove", move, { passive: false });
  element.addEventListener("touchend", end, { passive: false });
  element.addEventListener("touchcancel", end);
  element.addEventListener("mousedown", (press) => {
    start(press);
    const up = (release) => {
      end(release);
      document.removeEventListener("mousemove", move);
      document.removeEventListener("mouseup", up);
    };
    document.addEventListener("mousemove", move);
    document.addEventListener("mouseup", up);
  });
}

class Drag {
  constructor(bar) {
    this.bar = bar;
    this.held = null;  // where the finger went down and on which part of the bar, and its last movements
    follow(bar.row, { start: (e) => this.start(e), move: (e) => this.move(e), end: (e) => this.end(e) });
  }
  start(e) {
    if (this.bar.pinch.fingers || (e.touches && e.touches.length > 1) || e.target.closest(".rt-btn")) return;
    const [x, y] = pointOf(e), r = this.bar.el.getBoundingClientRect();
    this.held = { fromX: x, fromY: y, x: x, y: y, dx: x - r.left, dy: y - r.top, w: r.width, h: r.height,
                  moving: false, path: [] };
    e.stopPropagation();  // not a tap or swipe on the card
  }
  move(e) {
    const held = this.held, el = this.bar.el;
    if (!held || this.bar.pinch.fingers) return;
    const [x, y] = pointOf(e);
    if (!held.moving) {
      if (Math.abs(x - held.fromX) + Math.abs(y - held.fromY) < DRAG_FROM) return;
      held.moving = true;
      el.classList.add("rt-dragging");
      el.style.width = held.w + "px";  // a line that wraps keeps its shape while it moves
      this.bar.stopTick();
    }
    el.style.left = (x - held.dx) + "px";
    el.style.top = (y - held.dy) + "px";
    held.x = x;
    held.y = y;
    held.path.push([performance.now(), x, y]);
    if (held.path.length > 40) held.path.shift();
    e.preventDefault();
    e.stopPropagation();
  }
  end(e) {
    const held = this.held;
    if (!held) return;
    this.held = null;
    e.stopPropagation();
    if (!held.moving) return;
    const side = this.thrownTo(held);
    if (side) this.throwOut(side, held);
    else this.letGo(held);
  }
  // back to its place, as when a second finger comes down
  cancel() {
    if (this.held && this.held.moving) this.release();
    this.held = null;
  }
  release() {
    const { classList, style } = this.bar.el;
    classList.remove("rt-dragging");
    style.left = style.top = style.width = "";
  }
  letGo(held) {
    const { conf, place } = this.bar;
    // where the finger let go decides: a long line's middle is never near a corner
    const to = place.drop(held.x, held.y, held), sideways = landscape();
    this.release();
    conf[sideways ? "bar_region_landscape" : "bar_region"] = to.region;
    if (to.x != null) conf[sideways ? "bar_x_landscape" : "bar_x"] = to.x;
    this.keepHeight(to.height, sideways);
    this.bar.drawAnew();
    this.bar.tickAgain();
    if (to.region.includes("column")) {
      const height = place.keptHeight(to);  // now that it is drawn as what it became
      if (height !== to.height) {
        to.height = height;
        this.keepHeight(height, sideways);
        this.bar.drawAnew();
      }
    }
    tell("place:" + JSON.stringify({ region: to.region, vpos: to.height, land: sideways, x: to.x }));
  }
  // For the way the phone is held. Portrait's is landscape's too until landscape has a place of its own.
  keepHeight(height, sideways) {
    const conf = this.bar.conf;
    if (!sideways) conf.column_vertical = height;
    if (sideways || !REGIONS.includes(conf.bar_region_landscape)) conf.column_vertical_landscape = height;
  }

  // The side it leaves the screen by, or "". Thrown across to a side it docks there, so a throw counts only at the side
  // it sat at. Pushed out by half its width it leaves anyway; not a line, which is dragged sideways to become a stack.
  thrownTo(held) {
    const FAST = 0.4, SAT_AT = 40, OUT = 12;  // px a ms; px from the side (a part of the answer bar: 32); px over the edge
    const { conf, el, place } = this.bar;
    if (!conf.bar_tuck) return "";
    const room = place.room(), left = held.x - held.dx, sat = held.fromX - held.dx;
    const out = { left: room.left - left, right: left + held.w - room.right };
    const side = out.left > out.right ? "left" : "right";
    const [vx, vy] = this.speed(held.path);
    const thrown = Math.abs(vx) > FAST && Math.abs(vx) > Math.abs(vy) && (vx < 0) === (side === "left");
    const satThere = (side === "left" ? sat - room.left : room.right - sat - held.w) < SAT_AT;
    if (thrown && satThere && out[side] > OUT) return side;
    return el.classList.contains("rt-col") && out[side] > held.w / 2 ? side : "";
  }
  // px a ms, over the last moments
  speed(path) {
    const now = performance.now(), last = path.filter((p) => now - p[0] < 120);
    const from = last[0], to = last[last.length - 1];
    if (last.length < 2 || to[0] - from[0] <= 16) return [0, 0];  // it takes more than one frame to have a speed
    return [(to[1] - from[1]) / (now - from[0]), (to[2] - from[2]) / (now - from[0])];
  }
  // The tab is level with the middle of where the bar was; for one at the bottom of the page it is at the bottom too.
  throwOut(side, held) {
    const middle = Math.round(100 * (held.y - held.dy + held.h / 2) / window.innerHeight);
    const height = this.atBottom(held) ? TAB_END : between(LOWEST, middle, HIGHEST);
    this.bar.slide(side, "out", () => {
      this.release();
      this.bar.tab.tuck(side, height);
    });
  }
  // let go at the bottom, or thrown from there: a thumb's swipe to the side goes up a little
  atBottom(held) {
    const NEAR = 24, DRIFT = 72;  // px from the page's end
    const { place } = this.bar, under = (y) => window.innerHeight - (y - held.dy + held.h);
    // (a stack of a line or two ends a little higher on a tall page: its middle is no lower than HIGHEST)
    const sat = under(held.fromY) < NEAR || (place.stacked() && place.height() >= HIGHEST);
    return under(held.y) < NEAR || (sat && under(held.y) < Math.max(DRIFT, held.h / 2));
  }
}

// Two fingers on the bar set its text size, which all of it follows. The text size is the setting.
class Pinch {
  constructor(bar) {
    this.bar = bar;
    this.fingers = null;  // while two are down: how far apart they were, and the sizes then and now
    this.kept = null;  // the size set, until an update has it
    bar.row.addEventListener("touchstart", (e) => this.start(e), { passive: true });
    bar.row.addEventListener("touchmove", (e) => this.move(e), { passive: false });
    // It ends as soon as fewer than two fingers are down, on the bar or not: a touchend goes to where its finger first
    // came down, which can be the card. iOS cancels touches the system takes. And a first finger anywhere means that
    // every earlier one is up, whatever was missed.
    document.addEventListener("touchend", (e) => { if (e.touches.length < 2) this.end(); }, true);
    document.addEventListener("touchcancel", () => this.end(), true);
    document.addEventListener("touchstart", (e) => { if (e.touches.length < 2) this.end(); }, true);
  }
  apart(e) {
    const [a, b] = e.touches;
    return Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
  }
  start(e) {
    if (e.touches.length !== 2) return;
    this.bar.drag.cancel();
    const size = this.bar.place.font;  // the one drawn: a tall stack's is smaller than the setting
    this.fingers = { apart: this.apart(e), from: size, size: size };
    e.stopPropagation();
  }
  move(e) {
    const fingers = this.fingers;
    if (!fingers || e.touches.length !== 2) return;
    const was = fingers.size;
    const size = Math.round(between(SMALLEST, fingers.from * this.apart(e) / fingers.apart, LARGEST));
    if (size !== was) {
      this.set(size);
      if (size > was && !this.bar.place.fits()) this.set(was);
    }
    e.preventDefault();
    e.stopPropagation();
  }
  set(size) {
    this.fingers.size = size;
    this.kept = { size: size, until: Infinity };
    this.bar.conf.bar_font_size = size;
    this.bar.drawAnew();
  }
  end() {
    const fingers = this.fingers;
    if (!fingers) return;
    this.fingers = null;
    const changed = fingers.size !== fingers.from;
    this.kept = changed ? { size: fingers.size, until: Date.now() + HOLD_MS } : null;
    this.bar.tickAgain();
    if (changed) tell("size:" + fingers.size);
  }
  // An update made before the size was saved carries the old one.
  hold(conf) {
    if (!this.kept) return;
    if (conf.bar_font_size === this.kept.size || Date.now() > this.kept.until) this.kept = null;
    else conf.bar_font_size = this.kept.size;
  }
}

// Off the screen, a small tab with an arrow at the edge is left. A tap on it, or a pull inwards, brings the bar back;
// along the edge it can be moved up and down. Nothing in the bar is worked out or drawn meanwhile.
class Tab {
  constructor(bar) {
    this.bar = bar;
    this.el = bar.el.querySelector(".rt-tab");
    this.held = null;
    this.kept = null;  // the side set, until an update has it
    follow(this.el, { start: (e) => this.start(e), move: (e) => this.move(e), end: (e) => this.end(e) });
  }
  start(e) {
    this.held = null;
    if (e.touches && e.touches.length > 1) return;
    const [x, y] = pointOf(e);
    this.held = { x: x, y: y, at: this.bar.place.tabAt(this.bar.place.away()), moved: false };
    e.stopPropagation();
  }
  move(e) {
    const held = this.held, place = this.bar.place;
    if (!held) return;
    const [x, y] = pointOf(e), dx = x - held.x, dy = y - held.y;
    e.preventDefault();
    e.stopPropagation();
    if (!held.moved) {
      if (Math.abs(dx) + Math.abs(dy) < DRAG_FROM) return;
      if (Math.abs(dx) >= Math.abs(dy)) {  // pulled in, or further out, which does nothing
        this.held = null;
        if ((dx > 0) === (place.away() === "left")) this.untuck();
        return;
      }
      held.moved = true;
    }
    place.moveTab(held.at + dy);
  }
  end(e) {
    const held = this.held;
    if (!held) return;
    this.held = null;
    e.stopPropagation();
    if (e.type === "touchend") e.preventDefault();  // no click after it
    if (held.moved) this.keep(this.bar.place.away());
    else if (e.type !== "touchcancel") this.untuck();
  }
  // side: "" for back on the screen
  keep(side) {
    const { conf, place } = this.bar;
    conf.bar_away = side;
    if (side && window.innerHeight) conf.bar_away_y = place.tabHeight(side);
    this.kept = { side: side, y: conf.bar_away_y, until: Date.now() + HOLD_MS };
    place.tabSaid = "";
    tell("away:" + side + ":" + conf.bar_away_y);
  }
  tuck(side, height) {
    this.bar.stopTick();
    this.bar.conf.bar_away_y = height;
    this.keep(side);
    this.bar.data = null;  // back, it shows what Python sends then, not the numbers of this card
    this.bar.drawAnew();
    if (this.el.animate && !still()) {
      this.el.animate([{ transform: "translateX(" + (side === "left" ? -100 : 100) + "%)" }, { transform: "none" }],
                      { duration: 160, easing: "ease-out" });
    }
  }
  untuck() {
    this.bar.comesBackBy = this.bar.place.away();
    this.keep("");
    this.bar.el.classList.add("rt-hidden");  // until Python's answer, an update, has the numbers
    this.bar.laidOutFor = "";
  }
  hold(conf) {
    const kept = this.kept;
    if (!kept) return;
    if ((conf.bar_away === kept.side && conf.bar_away_y === kept.y) || Date.now() > kept.until) {
      this.kept = null;
    } else {
      conf.bar_away = kept.side;
      conf.bar_away_y = kept.y;
    }
  }
}
