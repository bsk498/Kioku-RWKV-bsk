"""-137, the heat map on the deck list and on a deck's page (custom/decks/heatmap.py, web/decks/heatmap.js), in the pages Anki
draws over a real collection, loaded in a browser. (What it counts: t137_heatdata.py.)

- Every day of the year has its square, in the step its reviews come to, today outlined; a tap on one tells what it was, and
  Show Cards asks Browse for just those. A finger along the days goes from one to the next, and doesn't leave the page;
  a second finger changes nothing for it.
- Other years by the arrows, which end where the reviews and the due days do; the year and the day picked stay while the page
  is brought up to date in place.
- Back on the list, and into a deck, the card is there at once, as high as it will be, and nothing asks the collection for it
  on the way.
- Its settings, each of them. Its colors get further from the card step by step, by day and by night, in every hue.

    KIOKU_APP=… KIOKU_REAL=… python3 t137_heatmap.py [OUT]
"""

import asyncio
import datetime
import os
import random
import sys
import traceback

OUT = sys.argv[1] if len(sys.argv) > 1 else ""
sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from decks135 import *  # noqa: E402, F403

from kioku.custom.bars import accent  # noqa: E402
from kioku.custom.decks import heatdata, heatmap  # noqa: E402

DAY, rnd = 86400, random.Random(3)
mw.pm.profileFolder = lambda: os.path.dirname(col.path)
END = col.sched.day_cutoff
TODAY = datetime.date.fromtimestamp(END - DAY)
EPOCH = datetime.date(1970, 1, 1)
CARD = {n: [int(c) for c in col.db.list("select id from cards where did=?", did)] for n, did in IDS.items()}
ALL = [c for cards in CARD.values() for c in cards]
PLAN = {}  # what was reviewed: (days ago, card) -> times
SHOWN = []  # what Browse was opened with
aqt.dialogs = types.SimpleNamespace(open=lambda name, _mw, search=None: SHOWN.append((name, search)))


def review(days_ago, cards, at=6.0):
    """Answers on that day."""
    first = int((END - DAY * (days_ago + 1) + at * 3600) * 1000)
    rows = [(first + i * 1000, c, 0, 3, 9, 3, 2500, 5000, 1) for i, c in enumerate(cards)]
    col.db.executemany("insert into revlog values (?,?,?,?,?,?,?,?,?)", rows)
    col.set_config("reviewed", rnd.random())
    for c in cards:
        PLAN[days_ago, c] = PLAN.get((days_ago, c), 0) + 1


def many(days_ago, among=None):
    return sum(n for (d, c), n in PLAN.items() if d == days_ago and (among is None or c in among))


for ago in range(0, 700):
    if ago < 6 or rnd.random() < 0.8:
        review(ago, [rnd.choice(ALL) for _ in range(rnd.choice((2, 9, 18, 33, 70)))])
for i, c in enumerate(ALL[::2]):
    col.db.execute("update cards set queue=2, type=2, ivl=9, due=? where id=?", col.sched.today + 1 + i % 25, c)
DUE = [n.deck_id for n in deckfacts.nodes(col.sched.deck_due_tree())]

READ = """() => { const card = document.getElementById("kc-heat"); if (!card) { return null; }
  const days = {}, b = card.getBoundingClientRect(), svgs = [...card.querySelectorAll(".kc-days svg")];
  svgs.forEach(s => { const a = +s.dataset.from, first = %d; s.querySelectorAll("path").forEach(p => {
    for (const m of p.getAttribute("d").matchAll(/M([\\d.]+) ([\\d.]+)/g)) {
      const week = Math.floor(m[1] / 10), down = Math.floor(m[2] / 10), lead = (new Date(a * 864e5).getUTCDay() - first + 7) %% 7;
      days[a - lead + 7 * week + down] = p.getAttribute("class"); } }); });
  const text = s => { const e = card.querySelector(s); return e ? e.innerText.replace(/\\s+/g, " ").trim() : null; };
  const live = d => { const e = card.querySelector(`button[data-go="${d}"]`); return !!e && !e.disabled && getComputedStyle(e).visibility === "visible"; };
  return {title: text("h2"), line: text(".kc-line"), days, parts: svgs.length, height: Math.round(b.height), width: Math.round(b.width), left: Math.round(b.left),
    figures: text("dl"), earlier: live(-1), later: live(1), now: live(0), label: card.querySelector(".kc-days").getAttribute("aria-label"),
    today: card.querySelectorAll(".kc-today").length, picked: card.querySelectorAll(".kc-picked").length,
    months: [...card.querySelectorAll(".kc-months span")].map(e => e.textContent).join(" "), wide: document.scrollingElement.scrollWidth - innerWidth}; }""" % heatmap._first_weekday()
WHERE = """day => { const card = document.getElementById("kc-heat"); card.scrollIntoView({block: "center"});
  for (const s of card.querySelectorAll(".kc-days svg")) { const a = +s.dataset.from; if (day < a || day >= +s.dataset.to) { continue; }
    const lead = (new Date(a * 864e5).getUTCDay() - %d + 7) %% 7, b = s.getBoundingClientRect(), u = b.width / s.viewBox.baseVal.width;
    return [b.left + (Math.floor((day - a + lead) / 7) * 10 + 4.3) * u, b.top + ((day - a + lead) %% 7 * 10 + 4.3) * u]; } return null; }""" % heatmap._first_weekday()


def number(day):
    return (day - EPOCH).days


NOW = number(TODAY)


def said(day):
    d = EPOCH + datetime.timedelta(days=day)
    if day == NOW:
        return "Today"
    return f"{d:%a}, {d:%b} {d.day}"


async def turn_to(ph, day):
    """By the arrows, where the day isn't in the year shown (in January, yesterday)."""
    for _ in range(4):
        if await ph.pg.evaluate(WHERE, day):
            return
        days = (await ph.pg.evaluate(READ))["days"]
        await press(ph, f"button[data-go='{-1 if day < min(map(int, days)) else 1}']")


async def tap_day(ph, day):
    """In the upper part of its square: Chromium gives a tap to the button within 10 px of it, which the phone doesn't."""
    await turn_to(ph, day)
    x, y = await ph.pg.evaluate(WHERE, day)
    await ph.pg.wait_for_timeout(60)
    x, y = await ph.pg.evaluate(WHERE, day)
    await ph.pg.touchscreen.tap(x, y - 4)
    await ph.pg.wait_for_timeout(120)
    return await ph.pg.evaluate(READ)


async def press(ph, sel):
    await ph.pg.evaluate("s => document.querySelector('#kc-heat ' + s).scrollIntoView({block: 'center'})", sel)
    await ph.tap(f"#kc-heat {sel}")
    return await ph.pg.evaluate(READ)


def reviews(n):
    return f"{n:,} review" + ("" if n == 1 else "s") if n else "No reviews"


def step(n, average):
    usual = max(20, average)
    return "h0" if not n else "h" + str(1 + sum(n > part * usual for part in (0.35, 0.75, 1.25, 2)))


async def on_the_list(ph):
    pg = ph.pg
    await ph.to("deckBrowser", 200)
    got = await pg.evaluate(READ)
    year = [number(datetime.date(TODAY.year, 1, 1)), number(datetime.date(TODAY.year + 1, 1, 1))]
    check("the deck list has the heat map, with this year", got and got["title"] == str(TODAY.year), got)
    check("... as wide as the list's own card, nothing runs over", (got["left"], got["width"], got["wide"]) == (16, 430, 0), got["left"], got["width"], got["wide"])
    check("... every day of it has one square", sorted(map(int, got["days"])) == list(range(*year)), len(got["days"]))
    counts = {ago: many(ago) for ago in range(0, 700)}
    average = round(sum(counts.values()) / len([1 for n in counts.values() if n]))
    wrong = [(d, k) for d, k in got["days"].items() if int(d) <= NOW and NOW - int(d) < 700 and k != step(counts[NOW - int(d)], average)]
    check("... in the step that its reviews come to", not wrong, wrong[:8], average)
    check("... in two halves at this width, so that a finger finds a day", got["parts"] == 2)
    check("... the months over them, today outlined", got["months"] == "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec" and got["today"] == 1, got["months"])
    year_ = [counts[ago] for ago in range(0, NOW - year[0] + 1)]
    ahead = [d for d in range(1, 400) if (TODAY + datetime.timedelta(days=d)).year == TODAY.year]
    ahead = sum(col.db.scalar("select count() from cards where queue=2 and due=?", col.sched.today + d) for d in ahead)
    label = f"{TODAY.year}: {sum(year_):,} reviews on {len([n for n in year_ if n])} days" + (f", {ahead} cards due" if ahead else "")
    check("... and said to VoiceOver", got["label"].replace(" 1 days", " 1 day").replace(" 1 cards", " 1 card") == label.replace(" 1 days", " 1 day").replace(" 1 cards", " 1 card"), got["label"], label)
    streak = next(i for i, n in counts.items() if not n)
    check("the streak and the average under it", got["figures"].startswith(f"Streak {streak} days Longest") and f"Daily Average {average} " in got["figures"], got["figures"], streak)
    check("what the colors say", got["line"] == "Less More Cards Due", got["line"])

    height = got["height"]
    for ago in (0, 1, 5, *(rnd.randrange(8, 400) for _ in range(5))):
        got = await tap_day(ph, NOW - ago)
        n = counts[ago]
        ok = got["line"] == f"{reviews(n)} {said(NOW - ago)}" + (" Show Cards" if n else "")
        check(f"a tap on the day {ago} days ago tells it", ok and got["picked"] == 1 and got["height"] == height, got["line"], n, got["height"], height)
    got = await tap_day(ph, NOW)
    if not got["picked"]:  # (it was)
        got = await tap_day(ph, NOW)
    got = await tap_day(ph, NOW)
    check("a second tap on it: back to the colors", got["picked"] == 0 and got["line"].startswith("Less"), got["line"])

    await tap_day(ph, NOW - 1)
    SHOWN.clear()
    await press(ph, "button[data-cards]")
    check("Show Cards: that day's, in Browse", SHOWN == [("Browser", ("prop:rated=-1",))], SHOWN)
    check("(which finds them)", len(col.find_cards("prop:rated=-1")) == len({c for d, c in PLAN if d == 1}))

    # along the days
    late = NOW - 3 if NOW - 70 >= year[0] else year[0] - 20  # (in the year before, while this one is young)
    await turn_to(ph, late)
    a, b = await pg.evaluate(WHERE, late), await pg.evaluate(WHERE, late - 42)
    before = await ph.sent("kc-gesture")
    await ph.finger("start", *a)
    seen = []
    for k in range(1, 11):
        await ph.finger("move", a[0] + (b[0] - a[0]) * k / 10, a[1] + (b[1] - a[1]) * k / 10)
        await pg.wait_for_timeout(16)
        seen.append((await pg.evaluate(READ))["line"])
    await ph.finger("end")
    await pg.wait_for_timeout(100)
    got = await pg.evaluate(READ)
    check("a finger along the days goes from one to the next", len(set(seen)) >= 3 and got["line"] == seen[-1] and got["picked"] == 1, seen)
    check("... and is no swipe of the page", await ph.sent("kc-gesture") == before and mw.state == "deckBrowser")
    line = got["line"]
    for across, down in ((0, 12), (4, 12), (6, 10)):
        await pg.evaluate("document.getElementById('kc-heat').scrollIntoView({block: 'center'})")
        await pg.wait_for_timeout(60)
        a = await pg.evaluate(WHERE, late - 57)
        await ph.finger("start", *a)
        for k in range(1, 9):
            await ph.finger("move", a[0] + across * k, a[1] + down * k)
            await pg.wait_for_timeout(16)
        await ph.finger("end")
        await pg.wait_for_timeout(150)
        check(f"a finger that scrolls the page picks no day ({across} aside for {down} down)", (await pg.evaluate(READ))["line"] == line)


async def two_fingers(ph):
    """A thumb that rests on the page, or a second finger on the days: the first one reads on."""
    pg = ph.pg
    await ph.to("deckBrowser", 150)
    late = NOW - 3 if NOW - 70 >= number(datetime.date(TODAY.year, 1, 1)) else number(datetime.date(TODAY.year, 1, 1)) - 20
    await turn_to(ph, late)

    async def fingers(kind, *at):  # (a touch is sent with all that are down; its end with those that are lifted)
        await ph.cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": i} for i, x, y in at]})
        await pg.wait_for_timeout(40)
        got = await pg.evaluate(READ)
        return got["line"] if got["picked"] else None

    await ph.finger("start", 5, 5), await ph.finger("end")
    a, b, c, d = [await pg.evaluate(WHERE, late - 7 * k) for k in (0, 3, 6, 8)]
    under = await pg.evaluate("(() => { const b = document.querySelector('#kc-heat dl').getBoundingClientRect(); return [b.left + 40, b.top + 20]; })()")
    for name, there in (("on the days", d), ("under them", under)):
        await fingers("touchStart", (0, *a))
        one = await fingers("touchMove", (0, *b))
        await fingers("touchStart", (0, *b), (1, *there))
        two = await fingers("touchMove", (0, *c), (1, *there))
        await fingers("touchEnd", (1, *there))
        again = await fingers("touchMove", (0, *b))
        wanted = [f"{reviews(many(NOW - day))} {said(day)}" for day in (late - 21, late - 42, late - 21)]
        check(f"a second finger {name}: the first one goes on along them", [(line or "").removesuffix(" Show Cards") for line in (one, two, again)] == wanted, one, two, again, wanted)
        check("... and still is no pull", await pg.evaluate("kcAlong") is True)
        await fingers("touchStart", (0, *b), (1, *there))
        await fingers("touchEnd", (0, *b))
        check("... until it is lifted: the other one reads nothing", await pg.evaluate("kcAlong") is False and await fingers("touchMove", (1, there[0] - 60, there[1])) == again, again)
        await fingers("touchEnd", (1, there[0] - 60, there[1]))


async def pulling(ph):
    """A short list, so that the days are in view at the page's top: a finger along them and on down is no Pull to Sync."""
    pg = ph.pg
    await ph.to("deckBrowser", 150)
    await pg.evaluate("[...document.querySelectorAll('tr.deck')].slice(3).forEach(r => { r.style.display = 'none'; }); scrollTo(0, 0)")
    await pg.wait_for_timeout(100)
    x, y, low = await pg.evaluate("""() => { const [a, b] = [...document.querySelectorAll("#kc-heat .kc-days svg")].map(s => s.getBoundingClientRect());
      return [a.left + 60, a.top + 10, b.top + b.height / 2]; }""")
    PULL = "(document.getElementById('kc-pull') || {style: {opacity: 0}}).style.opacity"
    told = len(await ph.sent("kcsync"))
    for name, steps in (("along and then down", [(5 * k, 0) for k in range(1, 9)] + [(40, 15 * k) for k in range(1, 9)]), ("slanted", [(30 * k, 15 * k) for k in range(1, 9)])):
        await ph.finger("start", x, y)
        shown = []
        for dx, dy in steps:
            await ph.finger("move", x + dx, y + dy)
            await pg.wait_for_timeout(16)
            shown.append(float(await pg.evaluate(PULL) or 0))
        at = await pg.evaluate("""() => [...document.querySelectorAll(".kc-days svg")].findIndex(s => s.querySelector(".kc-picked"))""")
        await ph.finger("end")
        await pg.wait_for_timeout(120)
        check(f"a finger {name} the days: nothing is pulled, no sync", shown[-1] == 0 and max(shown[9:] or [0]) == 0 and len(await ph.sent("kcsync")) == told, shown)
        check("... the day under it is picked, in the half of the year it is on", at == (1 if y + steps[-1][1] > low - 60 else 0), at, y, low)
    await pg.evaluate("scrollTo(0, 0)")
    await ph.finger("start", x, y)
    for k in range(1, 9):
        await ph.finger("move", x, y + 15 * k)
        await pg.wait_for_timeout(16)
    shown = float(await pg.evaluate(PULL) or 0)
    await ph.finger("end")
    await pg.wait_for_timeout(120)
    await pg.evaluate("document.querySelectorAll('tr.deck').forEach(r => { r.style.display = ''; })")
    check("straight down from the days: it is a pull", shown == 1 and len(await ph.sent("kcsync")) == told + 1, shown, await ph.sent("kcsync"))
    mw.state = "startup"


async def years(ph):
    pg = ph.pg
    await ph.to("deckBrowser", 150)
    await turn_to(ph, NOW)  # (in January what came before has left it at the year before)
    got = await press(ph, 'button[data-go="-1"]')
    check("the year before", got["title"] == str(TODAY.year - 1) and got["later"] and got["now"] and got["today"] == 0 and got["picked"] == 0, got["title"])
    first = number(datetime.date(TODAY.year - 1, 7, 4))
    got = await tap_day(ph, first)
    check("... a day of it", got["line"].startswith(f"{reviews(many(NOW - first))} {said(first)}"), got["line"])
    SHOWN.clear()
    if many(NOW - first):
        await press(ph, "button[data-cards]")
        check("... and its cards", SHOWN == [("Browser", (f"prop:rated={first - NOW}",))], SHOWN)
    line = (await pg.evaluate(READ))["line"]
    review(0, ALL[:3], at=9)
    loads = len([1 for k, _d in mw.web.did if k == "load"])
    mw.deckBrowser.refresh()
    finish()
    await ph.follow(200)
    got = await pg.evaluate(READ)
    check("brought up to date in place: that year and day are still there", len([1 for k, _d in mw.web.did if k == "load"]) == loads and
          (got["title"], got["line"], got["picked"]) == (str(TODAY.year - 1), line, 1), got["title"], got["line"])
    top = "Math.round(document.getElementById('kc-heat').getBoundingClientRect().top)"
    await pg.evaluate("scrollTo(0, 99999)")
    await pg.wait_for_timeout(100)
    was = await pg.evaluate(f"[scrollY, {top}]")
    review(0, ALL[:3], at=10)
    mw.deckBrowser.refresh()
    finish()
    await ph.follow(200)
    check("... and the page doesn't move for it, scrolled down to it", was[0] > 300 and was == await pg.evaluate(f"[scrollY, {top}]"), was, await pg.evaluate(f"[scrollY, {top}]"))
    got = await press(ph, 'button[data-go="0"]')
    check("Today: this year again", got["title"] == str(TODAY.year) and not got["now"])
    got = await tap_day(ph, NOW)
    check("... with the reviews made since", got["line"].startswith(f"{reviews(many(0))} Today"), got["line"], many(0))
    for _ in range(9):
        got = await pg.evaluate(READ)
        if not got["earlier"]:
            break
        got = await press(ph, 'button[data-go="-1"]')
    oldest = TODAY - datetime.timedelta(days=max(d for d, _c in PLAN))
    check("back to the year of the first review, no further", got["title"] == str(oldest.year) and not got["earlier"], got["title"])
    await press(ph, 'button[data-go="0"]')
    for _ in range(9):
        got = await pg.evaluate(READ)
        if not got["later"]:
            break
        got = await press(ph, 'button[data-go="1"]')
    last = TODAY + datetime.timedelta(days=25)
    check("... and ahead to that of the last card due", got["title"] == str(last.year), got["title"], last)
    ahead = NOW + 3
    got = await tap_day(ph, ahead)
    n = len(col.find_cards("prop:due=3"))
    check("a day ahead: the cards due then", got["line"] == f"{n} due {said(ahead)} Show Cards" and got["days"][str(ahead)].startswith("d"), got["line"], n)
    SHOWN.clear()
    await press(ph, "button[data-cards]")
    check("... in Browse", SHOWN == [("Browser", ("prop:due=3",))], SHOWN)
    if (await pg.evaluate(READ))["now"]:
        await press(ph, 'button[data-go="0"]')


def watched():
    """The questions asked of the collection from here on, on this thread."""
    asked, real = [], heatdata.Store._read
    heatdata.Store._read = lambda self, c, decks: asked.append(decks) or real(self, c, decks)
    return asked, lambda: setattr(heatdata.Store, "_read", real)


async def decks_page(ph):
    pg = ph.pg
    await ph.to("deckBrowser", 150)
    name = "History 1"
    mine = {c for n, cards in CARD.items() if n == name or n.startswith(name + "::") for c in cards}
    check("(a deck whose cards are its subdecks')", len(mine) > 0 and not CARD[name])
    await pg.evaluate("i => document.getElementById(i).scrollIntoView({block: 'center'})", str(IDS[name]))
    asked, undo = watched()
    HOLD[0] = True
    await ph.tap(f"tr.deck[id='{IDS[name]}'] a.deck", 400)  # (the page has settled)
    early = [d for k, d in mw.web.did if k == "load"][-1]
    first = await pg.evaluate(READ)
    check("into a deck: the card is there at once, with nothing known yet", inplace.view.shown.early and 'id="kc-heat"' in early and
          first["figures"].count("–") == 4 and set(first["days"].values()) == {"h0"}, first["figures"])
    check("... and nothing was asked for it", not asked, asked)
    study = await pg.evaluate("Math.round(document.getElementById('study').getBoundingClientRect().top)")
    loads = len([1 for k, _d in mw.web.did if k == "load"])
    # (a finger is on its way along the days as they come: the page hung)
    x, y, w, h = await pg.evaluate("(() => { const b = document.querySelector('#kc-heat .kc-days svg').getBoundingClientRect(); return [b.left, b.top, b.width, b.height]; })()")
    await ph.finger("start", x + w * 0.3, y + h / 2)
    for k in range(1, 4):
        await ph.finger("move", x + w * 0.3 + 10 * k, y + h / 2)
    finish()
    await ph.follow(250)
    undo()
    alive = True
    try:
        for k in range(4, 8):
            await asyncio.wait_for(ph.finger("move", x + w * 0.3 + 10 * k, y + h / 2), 5)
        await asyncio.wait_for(ph.finger("end"), 5)
    except TimeoutError:
        alive = False
    check("the days come while a finger is on them: the page goes on", alive)
    if not alive:
        raise SystemExit("the page hangs")
    await pg.wait_for_timeout(400)  # (Chromium takes a tap right after a quick slide for its end)
    if (await pg.evaluate(READ))["picked"]:
        await pg.evaluate("document.querySelector('#kc-heat [data-go=\"-1\"]').click()")
        await pg.evaluate("document.querySelector('#kc-heat [data-go=\"0\"]').click()")
    got = await pg.evaluate(READ)
    check("then its days, in place", len([1 for k, _d in mw.web.did if k == "load"]) == loads and "–" not in got["figures"] and len(set(got["days"].values())) > 2, got["figures"])
    check("... nothing on the page moves for them", got["height"] == first["height"] and
          study == await pg.evaluate("Math.round(document.getElementById('study').getBoundingClientRect().top)"), first["height"], got["height"])
    check("... as wide as Study Now", (got["left"], got["width"], got["wide"]) == (16, 430, 0), got["left"], got["width"], got["wide"])
    off = []
    for ago in range(0, 40):
        if NOW - ago >= number(datetime.date(TODAY.year, 1, 1)):
            line = (await tap_day(ph, NOW - ago))["line"]
            off += [] if line.startswith(f"{reviews(many(ago, mine))} ") else [(ago, line, many(ago, mine))]
            await tap_day(ph, NOW - ago)
    check("... the reviews of this deck, its subdecks' with them", not off, off[:4])
    ago = next(a for a in range(0, 40) if many(a, mine))
    await tap_day(ph, NOW - ago)
    SHOWN.clear()
    await press(ph, "button[data-cards]")
    check("... and Browse is asked for this deck's", SHOWN == [("Browser", (f"prop:rated={-ago}", "deck:current"))], SHOWN)
    check("(which finds them)", set(col.find_cards(f"prop:rated={-ago} deck:current")) == {c for d, c in PLAN if d == ago and c in mine})

    # a swipe back starts anywhere but on the days
    async def swipe(sel):
        x, y = await pg.evaluate("s => { const e = document.querySelector(s); e.scrollIntoView({block: 'center'}); const b = e.getBoundingClientRect(); return [b.left + 30, b.top + b.height / 2]; }", sel)
        n = len(await ph.sent("kc-gesture"))
        await ph.finger("start", x, y)
        for k in range(1, 6):
            await ph.finger("move", x + k * 30, y)
        await ph.finger("end")
        await pg.wait_for_timeout(80)
        return len(await ph.sent("kc-gesture")) - n

    setting(swipes=True)
    if await pg.evaluate("document.documentElement.outerHTML.includes('kc-gesture')"):
        check("a swipe over the days picks days", await swipe("#kc-heat .kc-days svg") == 0)
        check("... one over the title above them is the page's", await swipe("h3") == 1)

    # back on the list, and in again
    if mw.state != "overview":  # (that swipe went there)
        await ph.to("overview", 150)
    asked, undo = watched()
    HOLD[0] = True
    move("deckBrowser")
    await ph.follow(120)
    listed = await pg.evaluate(READ)
    check("back on the list: its own days, at once", inplace.view.shown.early and "–" not in listed["figures"] and listed["title"] == str(TODAY.year), listed["figures"])
    finish()
    await ph.follow(150)
    asked.clear()
    HOLD[0] = True
    move("overview")
    await ph.follow(120)
    again = await pg.evaluate(READ)
    check("into the deck again: its last known days at once, nothing asked", again["figures"] == got["figures"] and again["days"] == got["days"] and not asked, asked)
    finish()
    await ph.follow(150)
    undo()
    check("no page had to be loaded again for it", not any(inplace.view.missed.values()) and not inplace.view.lost, inplace.view.missed, inplace.view.lost)


async def folding(ph):
    """A drawing that was not read for."""
    await ph.to("deckBrowser", 150)
    review(0, ALL[:2], at=11)
    asked, undo = watched()
    HOLD[0] = True
    mw.deckBrowser._collapse(IDS["Algebra 1"])
    undo()
    check("a deck folded: nothing is read on the main thread", not asked, asked)
    finish()
    await ph.follow(100)
    mw.deckBrowser._collapse(IDS["Algebra 1"])
    finish()
    await ph.follow(100)


async def settings_of_it(ph):
    pg = ph.pg

    async def with_(**values):
        setting(**values)
        mw.web.did.clear()
        ph.at = 0
        mw.state = "startup"
        await ph.to("deckBrowser", 150)
        return await pg.evaluate(READ)

    got = await with_(heat_figures=False)
    check("no figures", got["figures"] is None and got["title"], got)
    got = await with_(heat_figures=True, heat_due=False)
    check("no days ahead", got["line"] == "Less More" and not [k for k in got["days"].values() if k[0] == "d"], got["line"])
    got = await with_(heat_due=True, heat_span="half")
    days = sorted(map(int, got["days"]))
    a, b = EPOCH + datetime.timedelta(days=days[0]), EPOCH + datetime.timedelta(days=days[-1] + 1)
    months = (b.year - a.year) * 12 + b.month - a.month
    check("six months: whole ones, today's and the next among them", (a.day, b.day, months) == (1, 1, 6) and got["parts"] == 1 and days[0] < NOW < days[-1], a, b, got["parts"])
    check("... named", " – " in got["title"] and got["title"].endswith(str((b - datetime.timedelta(days=1)).year)), got["title"])
    was, name = days[0], got["title"]
    for deck_ in ("History 1", "Algebra 2"):
        col.decks.set_current(IDS[deck_])
        heatdata.store.last.clear()
        HOLD[0] = True
        move("overview")
        await ph.follow(150)
        early = (await pg.evaluate(READ))["title"]
        finish()
        await ph.follow(150)
        check(f"... the same ones on a deck's page, before and after its days are known ({deck_})", early == (await pg.evaluate(READ))["title"] == name, early, name)
        await ph.to("deckBrowser", 150)
    for width in (462, 375, 302):
        await pg.set_viewport_size({"width": width, "height": 890})
        await pg.wait_for_timeout(120)
        at = [await pg.evaluate("(() => { const c = document.getElementById('kc-heat').getBoundingClientRect(), b = document.querySelector('#kc-heat [data-go=\"-1\"]').getBoundingClientRect(); return [Math.round(c.height), Math.round(b.left), Math.round(b.top - c.top)]; })()")]
        for go_ in ("-1", "-1", "0"):
            await pg.evaluate("g => document.querySelector(`#kc-heat [data-go='${g}']`).click()", go_)
            at.append(await pg.evaluate("(() => { const c = document.getElementById('kc-heat').getBoundingClientRect(), b = document.querySelector('#kc-heat [data-go=\"-1\"]').getBoundingClientRect(); return [Math.round(c.height), Math.round(b.left), Math.round(b.top - c.top)]; })()"))
        high = [h for h, *_ in at]  # (six months are 26 or 27 weeks: their squares differ by a hair)
        check(f"... the arrows stay where they are from one to the next ({width} wide)", len({tuple(b) for _, *b in at}) == 1 and max(high) - min(high) <= 10, at)
    await pg.set_viewport_size({"width": 462, "height": 890})
    await pg.wait_for_timeout(120)
    got = await press(ph, 'button[data-go="-1"]')
    check("... and the six before them", max(map(int, got["days"])) == was - 1, got["title"])
    got = await with_(heat_span="year")
    figures = got["figures"]
    out = [IDS["History 1"], IDS["Medicine"]]
    gone = {c for n, cards in CARD.items() if n.startswith(("History 1", "Medicine")) for c in cards}
    await with_(heat_left_out=[*out, 12345])
    off = []
    for ago in range(0, min(12, NOW - number(datetime.date(TODAY.year, 1, 1)))):
        line = (await tap_day(ph, NOW - ago))["line"]
        left = many(ago) - many(ago, gone)
        off += [] if line.startswith(reviews(left)) else [(ago, line, left)]
        await tap_day(ph, NOW - ago)
    check("decks left out, their subdecks with them (and one that is gone)", not off, off[:4])
    without = (await pg.evaluate(READ))["figures"]
    mw.deckBrowser._collapse(IDS["Algebra 1"])
    finish()
    await ph.follow(100)
    check("... still with a deck folded", (await pg.evaluate(READ))["figures"] == without != figures, without, figures)
    mw.deckBrowser._collapse(IDS["Algebra 1"])
    finish()
    await ph.follow(100)
    await tap_day(ph, NOW - 1)
    SHOWN.clear()
    await press(ph, "button[data-cards]")
    found = set(col.find_cards(" ".join(SHOWN[0][1])))
    check("... by Browse as well", found == {c for d, c in PLAN if d == 1 and c not in gone}, SHOWN, len(found))
    got = await with_(heat_left_out=[], heat_list=False)
    check("not under the deck list", got is None and not [d for _k, d in mw.web.did if 'id="kc-heat"' in d or "kcHeat = " in d])
    col.decks.set_current(IDS["History 1"])
    await ph.to("overview", 150)
    check("... and on a deck's page all the same", await pg.evaluate(READ) is not None)
    got = await with_(heat_list=True)
    await ph.to("overview", 150)
    setting(heat_list=False)
    HOLD[0] = True
    move("deckBrowser")
    await ph.follow(120)
    check("switched off on a deck's page: the list doesn't show it at once either", inplace.view.shown.early and await pg.evaluate(READ) is None)
    finish()
    await ph.follow(120)
    setting(heat_list=True, in_place=False)
    drawing, real_ = [], heatdata.Store._read
    heatdata.Store._read = lambda self, c, decks: drawing.append(any("put_" in f.name for f in traceback.extract_stack())) or real_(self, c, decks)
    for state in ("deckBrowser", "overview"):
        drawing.clear()
        await ph.to(state, 150)
        got = await pg.evaluate(READ)
        check(f"Fast Deck Pages off ({state}): it is there, read with the counts and not while the page waits", got is not None and "–" not in got["figures"] and
              drawing and not any(drawing), got, drawing)
    heatdata.Store._read = real_

    def looks():
        """How often every deck is counted while Anki looks ten times whether RWKV is done with this deck."""
        trees, plain = [], type(col.sched).deck_due_tree
        type(col.sched).deck_due_tree = lambda self, *a: trees.append(1) or plain(self, *a)

        def get_counts(_col):
            return None, True

        try:
            mw.overview._rwkv_count_generation += 1
            for _ in range(10):
                aqt.overview.QueryOp(parent=mw, op=get_counts, success=lambda _counts: None)._op(col)
        finally:
            type(col.sched).deck_due_tree = plain
        return len(trees)

    got = [looks()]
    for off in ({"heat_deck": False}, {"heat_deck": True, "enabled": False}, {"enabled": True, "in_place": True}):
        setting(**off)
        got.append(looks())
    check("... while RWKV scores: once for the page that is drawn, not at each look; never without the heat map there", got == [1, 0, 0, 1], got)
    setting(in_place=True)
    got = await with_(heat_list=True, heat_deck=False)
    check("on the list alone", got is not None)
    await ph.to("overview", 150)
    check("... not on a deck's page", await pg.evaluate(READ) is None)
    setting(heat_deck=True)


async def sizes(ph):
    pg = ph.pg
    await ph.to("deckBrowser", 150)
    await tap_day(ph, NOW - 2)
    line = (await pg.evaluate(READ))["line"]
    await pg.set_viewport_size({"width": 1002, "height": 462})
    await pg.wait_for_timeout(200)
    got = await pg.evaluate(READ)
    check("the phone on its side: the year in one row, the day still picked", got["parts"] == 1 and got["line"] == line and got["picked"] == 1 and got["wide"] == 0, got["parts"], got["line"])
    for width in (302, 196):
        await pg.set_viewport_size({"width": width, "height": 655})
        await pg.wait_for_timeout(200)
        got = await pg.evaluate(READ)
        over = await pg.evaluate("""() => { const c = document.getElementById("kc-heat").getBoundingClientRect(), out = [];
          document.querySelectorAll("#kc-heat h2, #kc-heat button, #kc-heat dt, #kc-heat dd, #kc-heat .kc-line b, #kc-heat .kc-line span, #kc-heat .kc-months span").forEach(e => {
            const b = e.getBoundingClientRect(); if (b.right > c.right + 1 || b.left < c.left - 1) { out.push(e.textContent); } }); return out; }""")
        check(f"large text (a page {width} wide): all of it inside the card", got["wide"] == 0 and not over, got["wide"], over)
        names = await pg.evaluate("""() => [...document.querySelectorAll("#kc-heat .kc-months")].flatMap(row => { const all = [...row.children].map(e => e.getBoundingClientRect());
          return all.slice(1).map((b, i) => Math.round(b.left - all[i].right)); })""")
        check(f"... no month's name over the next ({width})", min(names) >= 2, names)
        arrows = await pg.evaluate("""() => [-1, 1].map(d => document.querySelector(`#kc-heat [data-go="${d}"]`).getBoundingClientRect()).map(b => [Math.round(b.left), Math.round(b.top), Math.round(b.right)])""")
        check(f"... the arrows beside each other ({width})", arrows[0][1] == arrows[1][1] and arrows[0][2] == arrows[1][0], arrows)
        if width == 302:
            high = got["height"], (await tap_day(ph, NOW - 2))["height"], (await tap_day(ph, NOW - 2))["height"]
            check("... as high with a day picked as without", len(set(high)) == 1, high)
    setting(heat_span="half")
    for width in (281, 302, 375, 462):
        await pg.set_viewport_size({"width": width, "height": 890})
        mw.web.did.clear()
        ph.at, mw.state = 0, "startup"
        await ph.to("deckBrowser", 120)
        off, tops = [], set()
        for _ in range(3):
            got = await pg.evaluate("""() => { const r = document.createRange(), h = document.querySelector("#kc-heat h2"); r.selectNodeContents(h);
              const now = document.querySelector('#kc-heat [data-go="0"]'), t = document.createRange(); t.selectNodeContents(now);
              const a = [...r.getClientRects()], b = t.getBoundingClientRect(), up = document.querySelector('#kc-heat [data-go="-1"]').getBoundingClientRect();
              return [h.textContent, now.disabled ? 0 : Math.max(...a.map(l => Math.min(l.right - b.left, l.bottom - b.top, b.bottom - l.top))), Math.round(up.top - document.getElementById("kc-heat").getBoundingClientRect().top)]; }""")
            off += [got] if got[1] > -3 and got[1] != 0 else []
            tops.add(got[2])
            await press(ph, 'button[data-go="-1"]')
        check(f"six months on a page {width} wide: no title reaches Today, the arrows stay", not off and len(tops) == 1, off, tops)
    setting(heat_span="year")
    mw.web.did.clear()
    ph.at, mw.state = 0, "startup"
    await ph.to("deckBrowser", 120)
    LINES = """() => ({dd: [...document.querySelectorAll("#kc-heat dd")].filter(e => e.getBoundingClientRect().height > 25).map(e => e.textContent),
      dt: [...document.querySelectorAll("#kc-heat dt")].filter(e => e.getBoundingClientRect().height > 20).map(e => e.textContent),
      over: Math.max(...[...document.querySelectorAll("#kc-heat dl div")].map(e => e.getBoundingClientRect().right)) - document.querySelector("#kc-heat dl").getBoundingClientRect().right})"""
    for width in (393, 402, 414, 430, 440, 462):
        await pg.set_viewport_size({"width": width, "height": 890})
        await pg.wait_for_timeout(60)
        got = await pg.evaluate(LINES)
        check(f"a page {width} wide: no figure and no name of one over two lines", not got["dd"] and not got["dt"] and got["over"] < 1, got)
    await tap_day(ph, NOW - 2)
    small = await pg.evaluate("""() => [...document.querySelectorAll("#kc-heat button")].map(b => b.getBoundingClientRect()).filter(b => b.width && (b.height < 52 || b.width < 52)).length""")
    check("its buttons are 44 points and more at the usual text size (52px)", small == 0, small)
    boxed = await pg.evaluate("""() => {
      const theme = document.head.appendChild(document.createElement("style"));  // (as an add-on's theme has it)
      theme.textContent = "button { background: #ccc !important; border: 1px solid #999 !important; box-shadow: 0 1px 2px #000 !important; border-radius: 0 !important; }";
      const all = [...document.querySelectorAll("#kc-heat button")].map(b => [getComputedStyle(b), getComputedStyle(b, "::before")])
        .filter(([b, pill]) => b.backgroundColor !== "rgba(0, 0, 0, 0)" || b.boxShadow !== "none" || b.borderTopWidth !== "0px" || pill.borderRadius !== "18px").length;
      theme.remove(); return all; }""")
    check("... and pills, whatever a theme gives every button", boxed == 0, boxed)
    gone = await pg.evaluate("""() => ["visibility: hidden", "opacity: 0", "display: none", "color: transparent"].filter(rule => {
      const theme = document.head.appendChild(document.createElement("style"));
      theme.textContent = `#studiedToday, #studiedToday span { ${rule} !important; }`;
      const bad = ["#studiedToday", "#studiedToday span"].map(q => document.querySelector(q)).some(e => { const s = getComputedStyle(e);
        return s.visibility !== "visible" || s.opacity !== "1" || s.color === "rgba(0, 0, 0, 0)" || !e.getBoundingClientRect().height; });
      theme.remove(); return bad; })""")
    check("the line about today over it stays, if a theme hides it", gone == [], gone)
    await tap_day(ph, NOW - 2)


LOOK = """() => { const c = document.createElement("canvas").getContext("2d", {willReadFrequently: true}), of = e => getComputedStyle(e);
  const grounds = [of(document.documentElement).backgroundColor, of(document.body).backgroundColor, of(document.getElementById("kc-heat")).backgroundColor];
  const over = (color, opacity) => { c.globalAlpha = 1; c.clearRect(0, 0, 1, 1); for (const g of grounds) { c.fillStyle = g; c.fillRect(0, 0, 1, 1); }
    if (color) { c.globalAlpha = +opacity; c.fillStyle = color; c.fillRect(0, 0, 1, 1); } return [...c.getImageData(0, 0, 1, 1).data].slice(0, 3); };
  const days = document.querySelector("#kc-heat .kc-days path.h0");
  return [over(), over(of(days).fill, of(days).opacity), ...[...document.querySelectorAll("#kc-heat .kc-scale i")].map(i => over(of(i).backgroundColor, of(i).opacity))]; }"""


def light(rgb):
    lin = [v / 255 / 12.92 if v / 255 <= 0.04045 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


async def colors(ph):
    pg = ph.pg
    for name, tint, depth in [(name, "plain", "soft") for name in (*accent.COLOURS, "accent")] + [
        (name, "accent", depth) for name in ("green", "blue", "accent") for depth in ("medium", "deep")]:
        setting(heat_color=name, accent="orange" if name == "accent" else "blue", page_tint=tint, page_depth=depth)
        mw.web.did.clear()
        ph.at, mw.state = 0, "startup"
        await ph.to("deckBrowser", 80)
        for night in (False, True):
            await pg.evaluate("n => document.documentElement.classList.toggle('night-mode', n)", night)
            ground, *steps = [light(rgb) for rgb in await pg.evaluate(LOOK)]
            ratios = [(max(s, ground) + 0.05) / (min(s, ground) + 0.05) for s in steps]
            apart = [b / a for a, b in zip(ratios, ratios[1:])]
            check(f"{name} on {tint}, {depth}, {'dark' if night else 'light'}: each step stands out more than the one before, the first more than a day with nothing",
                  1.05 < ratios[0] < 1.35 and min(apart) > 1.13, [round(r, 2) for r in ratios])
        if name in ("blue", "accent") and tint == "plain":
            rgb = (await pg.evaluate(LOOK))[5]
            want = accent.COLOURS["orange" if name == "accent" else name][2]
            check(f"... {name}: that color itself", all(abs(int(want[1 + 2 * i : 3 + 2 * i], 16) - rgb[i]) < 3 for i in range(3)), rgb, want)
        await pg.evaluate("document.documentElement.classList.remove('night-mode')")
    setting(heat_color="green", accent="blue", page_tint=custom.config.DEFAULTS["page_tint"], page_depth=custom.config.DEFAULTS["page_depth"])


WORDS = """() => { const c = document.createElement("canvas").getContext("2d", {willReadFrequently: true});
  const over = (...colors) => { c.clearRect(0, 0, 1, 1); for (const v of colors) { c.fillStyle = v; c.fillRect(0, 0, 1, 1); } return [...c.getImageData(0, 0, 1, 1).data].slice(0, 3); };
  const of = e => getComputedStyle(e), card = of(document.getElementById("kc-heat")).backgroundColor, page = [of(document.documentElement).backgroundColor, of(document.body).backgroundColor];
  return {ground: over(...page, card), said: over(...page, card, of(document.querySelector("#kc-heat [data-go]:not(:disabled)")).color)}; }"""


async def words(ph):
    """The arrows, Today and Show Cards are in the accent color, as dark as words need it, on both screens alike."""
    col.decks.set_current(IDS["History 1"])
    for tint in ("plain", "sky"):
        for accent_ in ("blue", "yellow", "green"):
            got = {}
            for state in ("deckBrowser", "overview"):
                setting(page_tint=tint, accent=accent_)
                mw.web.did.clear()
                ph.at, mw.state = 0, "startup"
                await ph.to(state, 120)
                for night in (False, True):
                    await ph.pg.evaluate("n => document.documentElement.classList.toggle('night-mode', n)", night)
                    both = await ph.pg.evaluate(WORDS)
                    a, b = sorted(light(rgb) for rgb in both.values())
                    got[state, night] = both["said"], round((b + 0.05) / (a + 0.05), 1)
            check(f"{tint}, {accent_}: the words' color, readable on both screens", min(r for _c, r in got.values()) >= 4 and
                  all(max(abs(x - y) for x, y in zip(got["deckBrowser", n][0], got["overview", n][0])) <= 3 for n in (False, True)), got)
    setting(page_tint="plain", accent="orange", ios_pages=False)  # (the page's own colors come with the iOS look)
    mw.web.did.clear()
    ph.at, mw.state = 0, "startup"
    await ph.to("deckBrowser", 120)
    for night in (False, True):
        await ph.pg.evaluate("n => document.documentElement.classList.toggle('night-mode', n)", night)
        want = accent.colour(True) if night else accent.fill(False)
        rgb = (await ph.pg.evaluate("getComputedStyle(document.querySelector('#kc-heat [data-go]:not(:disabled)')).color")).strip("rgb()").split(",")
        check(f"without the iOS look, {'dark' if night else 'light'}: the words are in the accent too", all(abs(int(want[1 + 2 * i : 3 + 2 * i], 16) - int(rgb[i])) < 3 for i in range(3)), rgb, want)
    await ph.pg.evaluate("document.documentElement.classList.remove('night-mode')")
    setting(page_tint=custom.config.DEFAULTS["page_tint"], accent="blue", ios_pages=True)


async def nothing_yet(ph):
    """A collection with no review, and one of today only."""
    col.db.execute("delete from revlog")
    heatdata.store.forget()
    col.set_config("reviewed", 0)
    mw.state = "startup"
    await ph.to("deckBrowser", 150)
    got = await ph.pg.evaluate(READ)
    check("no review yet: an empty year, and figures of nothing", got["title"] == str(TODAY.year) and got["figures"].startswith("Streak 0 days") and not got["earlier"], got["figures"])
    PLAN.clear()
    review(0, ALL[:1])
    await ph.to("deckBrowser", 150)
    mw.deckBrowser.refresh()
    finish()
    await ph.follow(150)
    got = await tap_day(ph, NOW)
    check("the first one", got["line"] == "1 review Today Show Cards" and got["figures"].startswith("Streak 1 day "), got["line"], got["figures"])
    check("no script fails in a page", not ph.errors, ph.errors)


async def main():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx = await browser.new_context(viewport={"width": 462, "height": 890}, has_touch=True, device_scale_factor=2 if OUT else 1)
        ph = await Phone(ctx).on()
        only = os.environ.get("PART", "")
        mw.state = "startup"
        for part in (on_the_list, two_fingers, pulling, years, decks_page, folding, settings_of_it, sizes, colors, words, nothing_yet):
            if not only or part.__name__ == only:
                await part(ph)
        await browser.close()


try:
    asyncio.run(main())
except Exception:  # (or the browser would keep it from ending)
    traceback.print_exc()
    FAILS.append("crash")
print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
