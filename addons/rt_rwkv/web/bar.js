// The bar on the card. Python (bar.py) calls rtBar.update(data, conf) with each card, its answer and whatever lands in
// the background; between two updates the page works the clock out by itself.
//
// bar.py puts bar-fields.js, bar-place.js, bar-touch.js and this file into the page as one script.

const BODY = `<div class="rt-row"><span class="rt-fields"></span><span class="rt-progress"></span>` +
  `<span class="rt-btn rt-settings">Settings</span></div>` +
  `<div class="rt-tab"><svg viewBox="0 0 10 16"><path d="M7.5 2.5 2.5 8l5 5.5"/></svg></div>`;
const COLOURS = ["label", "value", "prog_pass", "prog_again", "prog_learn", "prog_new", "prog_track", "prog_solid"];
// The clock's tick: slower once nothing it shows has changed for a while (minutes only), so that it wakes the page less
// often. A minute then shows up to 5 s late.
const FAST_MS = 1000, SLOW_MS = 5000, QUIET_TICKS = 3;
// what the kit sets on the page when the phone was turned: where the screen's edges and its own bars are
const INSETS = ["--kioku-safe-left", "--kioku-safe-right", "--kioku-safe-top", "--kc-out-t", "--kc-out-b"];

class Bar {
  constructor() {
    this.data = null;  // null while it is off the screen: only the settings are known
    this.conf = null;
    this.confText = "";
    this.receivedAt = 0;
    this.hidden = false;
    this.laidOutFor = "";  // what its layout was made for: the settings, hidden or not, the page's shape
    this.timer = null;
    this.quiet = 0;  // ticks without a change
    this.turn = null;  // while the phone is being turned
    this.wide = landscape();
    this.comesBackBy = "";  // the side it slides in from with the next update
    this.stripOf = null;  // the data the strip's pieces were made from
    this.spent = 0;  // the seconds of answers in it
    this.place = new Place(this);
    this.el = null;
    document.addEventListener("visibilitychange", () => this.seen(!document.hidden));
  }

  // ---- what Python calls
  update(data, conf) {
    const first = !this.el;
    this.take(data, conf);
    this.receivedAt = Date.now() / 1000;
    this.render();
    if (first) {
      this.place.keepOnScreen();
      this.comeIn();
    }
    if (this.comesBackBy && !this.place.away()) {
      this.slide(this.comesBackBy, "in");
      this.comesBackBy = "";
    }
    if (data.paint_token) this.sayPainted(data.paint_token);
    this.tickAgain();
  }
  // off the screen: the settings, no numbers
  away(conf) {
    if (!this.el) this.build();
    this.tab.hold(conf);
    if (!conf.bar_away) return;  // called back since: update() is on its way
    this.take(null, conf);
    this.stopTick();
    this.render();
  }
  hide() {
    this.hidden = true;
    if (this.el) {
      this.el.classList.add("rt-hidden");
      this.laidOutFor = "";
    }
    document.documentElement.classList.remove("rt-pad-top", "rt-pad-bottom");
    this.stopTick();
  }

  // ---- what Kioku's kit calls: the phone is turned; a swipe from the screen's edge calls the bar back
  turned() { this.replace(); }
  turning() { return !!this.turn; }
  calledBack() { if (this.tab) this.tab.kept = null; }  // (kept since it went off, against updates made before that)

  take(data, conf) {
    if (!this.el) this.build();
    this.pinch.hold(conf);
    this.tab.hold(conf);
    this.data = data;
    this.conf = conf;
    this.confText = JSON.stringify(conf);
    this.hidden = false;
  }
  sayPainted(token) {  // two frames on, the card is on the screen
    requestAnimationFrame(() => requestAnimationFrame(() => tell("painted:" + token)));
  }

  // ---- drawing
  build() {
    const el = this.el = document.createElement("div");
    el.id = "rt-bar";
    // Out of the accessibility tree: written anew each second, the bar would send macOS accessibility clients a stream
    // of updates, and Qt WebEngine can crash handling one for an element that is already gone.
    el.setAttribute("aria-hidden", "true");
    el.setAttribute("role", "presentation");
    el.innerHTML = BODY;
    document.body.appendChild(el);
    const part = (name) => el.querySelector(name);
    this.row = part(".rt-row");
    this.fields = { el: part(".rt-fields"), html: "" };
    this.strip = { el: part(".rt-progress"), html: "", width: 0, rest: "" };
    part(".rt-settings").addEventListener("click", () => tell("settings"));
    this.row.classList.add("rt-drag");
    this.pinch = new Pinch(this);
    this.drag = new Drag(this);
    this.tab = new Tab(this);
    for (const kind of ["click", "touchstart", "touchend"]) {
      el.addEventListener(kind, (e) => e.stopPropagation());  // not a tap on the card
    }
    this.watchPage();
  }
  drawAnew() {
    this.laidOutFor = "";
    this.render();
  }
  // Whether anything on the screen changed.
  render() {
    if (!this.data && !this.place.away()) return false;  // called back: the numbers are on their way
    const laidOut = this.layOut();
    const drawn = !this.hidden && !this.place.away() && this.draw();
    if (laidOut || drawn) this.padPage();
    return drawn;
  }
  // The layout and colours, only when the settings or the page's shape changed: the same class and style set again at
  // every tick would make WebKit restyle the bar.
  layOut() {
    const { el, conf, place } = this, wanted = [this.confText, this.hidden, landscape()].join("|");
    if (this.laidOutFor === wanted) return false;
    this.laidOutFor = wanted;
    const region = place.region(), stacked = place.stacked(), side = place.away();
    const classes = ["rt-bar", "rt-fixed"];
    if (side) classes.push("rt-away", "rt-away-" + side);
    else classes.push("rt-r-" + region);
    if (stacked && !side) classes.push("rt-col", ...(conf.column_background ? ["rt-panel"] : []));
    if (this.hidden) classes.push("rt-hidden");
    if (this.turn) classes.push("rt-turning");
    el.className = classes.join(" ");
    place.layOut();
    el.style.opacity = between(20, conf.bar_opacity == null ? 100 : conf.bar_opacity, 100) / 100;
    for (const name of COLOURS) {
      const colour = conf[name + "_color"], property = "--rt-" + name.replace("_", "-") + "-color";
      if (colour) put(el, property, colour);
      else el.style.removeProperty(property);
    }
    put(document.body, "--rt-font", (conf.bar_font_size || 12) + "px");
    // on <html>: Anki writes the body's classes anew with every card
    const padded = !this.hidden && !stacked && !side, top = region.startsWith("top");
    document.documentElement.classList.toggle("rt-pad-top", padded && top);
    document.documentElement.classList.toggle("rt-pad-bottom", padded && !top);
    place.fitSides();
    return true;
  }
  // The card keeps clear of all of a line, also of one that wrapped.
  padPage() {
    const { el } = this;
    if (this.hidden || el.classList.contains("rt-col") || el.classList.contains("rt-away")) return;
    put(document.body, "--rt-pad", (el.offsetHeight + EDGE) + "px");
  }
  draw() {
    const now = moment(this.data, this.receivedAt, this.conf), html = fieldsHtml(now), { fields } = this;
    const changed = fields.html !== html;
    if (changed) fields.el.innerHTML = fields.html = html;
    return this.drawStrip(now) || changed;
  }
  drawStrip(now) {
    const { strip, conf, data } = this, shown = conf.bar_progress ? "" : "none";
    if (strip.el.style.display !== shown) strip.el.style.display = shown;
    if (shown) return false;
    let changed = false;
    // (no segments: today's answers aren't read yet, those drawn before stay)
    if (this.stripOf !== data && (data.segments || !strip.html)) {
      const { html, spent } = stripPieces(data.segments || [], conf.prog_style === "solid");
      this.spent = spent;
      if (strip.html !== html) {
        strip.el.innerHTML = strip.html = html;
        strip.width = strip.el.clientWidth;
        strip.rest = "";
        changed = true;
      }
    }
    this.stripOf = data;
    const rest = restGrow(this.spent, now.remaining || 0, strip.width);
    if (strip.rest === rest) return changed;
    strip.el.lastElementChild.style.flexGrow = strip.rest = rest;
    return true;
  }

  // ---- the clock
  stopTick() {
    clearTimeout(this.timer);
    this.timer = null;
  }
  tickAgain() {
    this.quiet = 0;
    this.stopTick();
    this.waitForTick();
  }
  waitForTick() {
    if (!this.data || this.hidden || document.hidden || this.place.away()) return;
    this.timer = setTimeout(() => {
      this.quiet = this.render() ? 0 : this.quiet + 1;
      this.waitForTick();
    }, this.quiet >= QUIET_TICKS ? SLOW_MS : FAST_MS);
  }
  // the page came into sight, or left it (Kioku in the background, another screen): no ticks meanwhile
  seen(now) {
    this.stopTick();
    if (now && this.data && !this.hidden) {
      this.render();
      this.tickAgain();
    }
  }

  // ---- movement
  // The row from beyond the side ("in") or out to it; then() once it is there.
  slide(side, way, then = () => {}) {
    const { row } = this, IN = "cubic-bezier(.2,.8,.2,1)";
    if (!row.animate || still()) {
      then();
      return;
    }
    const beyond = { transform: "translateX(" + (side === "left" ? -1 : 1) * (row.offsetWidth + 24) + "px)" };
    const here = { transform: "translateX(0px)" }, out = way === "out";
    row.animate(out ? [here, beyond] : [beyond, here], { duration: 190, easing: out ? "ease-in" : IN });
    if (out) setTimeout(then, 180);
  }
  comeIn() {
    if (!this.row.animate || still()) return;
    for (const part of [this.row, this.tab.el]) {  // (the bar's own opacity is a setting)
      part.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 140, easing: "ease-out" });
    }
  }

  // ---- the page changes under it
  watchPage() {
    window.addEventListener("resize", () => {
      if (landscape() === this.wide) this.replace();
      else this.turns();
    });
    // iOS's own turn is over, and window.orientation right; also from one side to the other, which is no resize
    window.addEventListener("orientationchange", () => {
      window.kcSide = "";
      this.replace();
      setTimeout(() => this.replace(), 300);
    });
    // Kioku says where the screen's edges are after its window has turned, which can be after both of those. The kit
    // writes other things on <html> with every card: those don't concern the bar.
    const page = document.documentElement;
    const insets = () => INSETS.map((name) => page.style.getPropertyValue(name)).join();
    let before = insets();
    new MutationObserver(() => {
      const now = insets();
      if (now === before) return;
      before = now;
      this.place.fitSides();
      this.place.keepOnScreen();
      this.padPage();  // (a line with less room can wrap)
    }).observe(page, { attributes: true, attributeFilter: ["style"] });
  }
  // where it belongs on the page as it is now, before the page is drawn
  replace() {
    if (!this.el) return;
    this.place.fitSides();
    this.render();
    this.place.keepOnScreen();
    this.padPage();
  }
  // The page hears of a turn bit by bit: its new size, the answer buttons' new height, the screen's edges, and last
  // which side the Dynamic Island is on. Each would move the bar in plain sight, so it is out of sight from the first
  // of them until it has stayed in one place for a few frames.
  turns() {
    this.wide = landscape();
    if (this.hidden) return;
    const began = !this.turn;
    this.turn = { began: performance.now(), frames: 0, at: "" };
    this.el.classList.add("rt-turning");
    this.replace();
    if (began) requestAnimationFrame(() => this.settle());
  }
  settle() {
    const STILL = 3, LEAST_MS = 100, MOST_MS = 700, { turn, el } = this;
    this.replace();
    const r = el.getBoundingClientRect();
    const at = [innerWidth, innerHeight, r.left, r.top, r.width, r.height].map(Math.round).join() +
      document.documentElement.getAttribute("data-kc-join");  // (the kit joins the bar to its own)
    turn.frames = at === turn.at ? turn.frames + 1 : 0;
    turn.at = at;
    const spent = performance.now() - turn.began;
    const unknown = landscape() && islandSide() === "both" && this.place.safe("left") > 0;
    if (spent < LEAST_MS || (spent < MOST_MS && (unknown || turn.frames < STILL))) {
      requestAnimationFrame(() => this.settle());
      return;
    }
    this.turn = null;
    el.classList.remove("rt-turning");
    this.comeIn();
  }
}

if (!window.rtBar) window.rtBar = new Bar();
