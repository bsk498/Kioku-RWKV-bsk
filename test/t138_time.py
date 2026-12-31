"""-138, Remaining Time's Days and Time of Day tabs, what they count and what they draw:

- The database adds the answers up, by day and by quarter of an hour, in place of a loop over each answer. Every figure is
  what the loop said, which stays here as the reference (then_daily, then_by_hour): new, learning, relearning, review and
  filtered answers, rows that Set Due Date, Forget and rescheduling write, answers over 60 seconds and of no time, a
  card's first answer before the range, answers at the very ends of a day; in several time zones, over a change to summer
  time and back, with other hours at which a day begins.
- 90 and 365 days are drawn in weeks: 13 and 52 blocks of seven days, counted back from today, each as high as its
  average day. The tiles still count the days of the range. A week without study is no bar and a gap in the lines.
- What a tap says of a week, the sentence for VoiceOver, the labels under a chart.
- Speed's figures are the same.

RT_ADDONS: another copy of the add-on.

    KIOKU_APP=… KIOKU_REAL=… python3 t138_time.py
"""

import importlib
import os
import random
import re
import sys
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = [sys.argv[0]]
sys.path.insert(0, HERE)
FAILS, COUNT = [], [0]


def check(name, ok, *detail):
    COUNT[0] += 1
    print(("ok   " if ok else "FAIL ") + name, *(() if ok else [str(d)[:700] for d in detail]), flush=True)
    if not ok:
        FAILS.append(name)


import board135  # noqa: E402

DAY = 86400
b = board135.Board()
db = b.col.db
R = importlib.import_module("rt_rwkv.dashboard.revstats")
V = importlib.import_module("rt_rwkv.revlog")
charts = importlib.import_module("rt_rwkv.dashboard.charts")
days_tab = importlib.import_module("rt_rwkv.dashboard.days_tab")
hours_tab = importlib.import_module("rt_rwkv.dashboard.hours_tab")
weekly = getattr(R, "weekly", lambda col, days: (R.daily(col, days),) * 2)  # (the build before had none)
width_of = getattr(charts, "width_of", lambda text: 6.3 * len(text))


# --- as it was before -138 ----------------------------------------------------------------------------------------------
def then_answers(col, days):
    return col.db.all(
        f"select id, cid, {V.KIND_SQL}, ease, min(time, 60000) from revlog "
        f"where id > ? and {V.RATED_SQL} and time > 0 order by id",
        (col.sched.day_cutoff - days * DAY) * 1000,
    )


def share(part, whole, fewest):
    return part / whole if whole >= fewest else None


def then_daily(col, days):
    firsts = V.first_answers(col, (col.sched.day_cutoff - days * DAY) * 1000)
    kinds, first_day = ("new", "lrn", "rev"), col.sched.day_cutoff - days * DAY
    minutes, cards, passed = {k: [0.0] * days for k in kinds}, {k: [0] * days for k in kinds}, [0] * days
    for rid, cid, kind_sql, ease, ms in then_answers(col, days):
        i = (rid // 1000 - first_day) // DAY
        if not 0 <= i < days:
            continue
        kind = V.answer_kind(kind_sql, firsts.get(cid) == rid)
        minutes[kind][i] += ms / 60000.0
        cards[kind][i] += 1
        if kind == "rev":
            passed[i] += ease > 1
    total_cards = [sum(cards[k][i] for k in kinds) for i in range(days)]
    total_minutes = [sum(minutes[k][i] for k in kinds) for i in range(days)]
    return {
        "labels": [R.day_label(col.sched.day_cutoff, i - days + 1) for i in range(days)],
        "minutes": minutes,
        "total_minutes": total_minutes,
        "total_cards": total_cards,
        "sec_per_card": [share(60 * m, n, 1) for m, n in zip(total_minutes, total_cards)],
        "retention": [share(p, n, 5) for p, n in zip(passed, cards["rev"])],
        "review_retention": share(sum(passed), sum(cards["rev"]), 1),
    }, (cards, passed)


def then_by_hour(col, days):
    answers, reviews, passed = [0] * 24, [0] * 24, [0] * 24
    seconds, review_seconds = [0.0] * 24, [0.0] * 24
    for rid, _cid, kind_sql, ease, ms in then_answers(col, days):
        h = time.localtime(rid / 1000).tm_hour
        answers[h] += 1
        seconds[h] += ms / 1000.0
        if kind_sql == 1:
            reviews[h] += 1
            passed[h] += ease > 1
            review_seconds[h] += ms / 1000.0
    few = max(20, sum(answers) // 100)
    return {
        "answers": answers,
        "sec_per_card": [share(s, n, few) for s, n in zip(seconds, answers)],
        "review_sec": [share(s, n, few) for s, n in zip(review_seconds, reviews)],
        "retention": [share(p, n, few) for p, n in zip(passed, reviews)],
    }


def same(a, b):
    """Counts and texts exactly, sums of seconds to a billionth: they are added up in another order."""
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, float) and b is not None:
        return abs(a - b) <= 1e-9 * max(1.0, abs(a))
    return a == b


def differs(then, now):
    return [name for name, value in then.items() if not same(value, getattr(now, name))]


# --- a log with all there can be ------------------------------------------------------------------------------------------
def collection(cutoff):
    """The day ends at `cutoff`."""
    asked = []

    def every(sql, *args):
        rows = db.all(sql, *args)
        asked.append((sql, len(rows)))
        return rows

    shown = types.SimpleNamespace(all=every, scalar=db.scalar)
    return types.SimpleNamespace(sched=types.SimpleNamespace(day_cutoff=cutoff), db=shown, asked=asked)


def fill(cutoff, days=420, seed=3):
    rng, rows = random.Random(seed), {}
    end = cutoff * 1000

    def add(at, card, ease, ms, kind, last=9):
        while at in rows:
            at += 1
        rows[at] = (at, card, -1, ease, 10, last, 2500, ms, kind)

    cards = range(1, 1500)
    for ago in range(days):
        if ago in (12, 13, 40, *range(100, 117)):  # days off, two weeks among them
            continue
        for _ in range(rng.randrange(3, 90)):
            at = end - ago * DAY * 1000 - rng.randrange(1, DAY * 1000)
            kind = rng.choice((0, 0, 1, 1, 1, 2, 3, 3, 4, 5))
            last = rng.choice((9, 0, -600, -86400, 1)) if kind == 3 else 9  # (of a day or more, or a step)
            ease = 0 if kind in (4, 5) or rng.random() < 0.02 else rng.randrange(1, 5)
            ms = rng.choice((0, 1, 60000, 60001, 200000, rng.randrange(300, 90000)))
            add(at, rng.choice(cards), ease, ms, kind, last)
    for days_back in (1, 7, 30, 90, 91, 365):  # the ends of a day, and those of each range
        for off in (-1000, -1, 0, 1, 999, 1000):
            add(end - days_back * DAY * 1000 + off, 2000 + days_back, 3, 7000, 1)
    for card, kinds in ((3001, (4, 0)), (3002, (0, 0)), (3003, (5, 1, 0))):  # its first row is not its first answer
        for i, kind in enumerate(kinds):
            add(end - 5 * DAY * 1000 + 5000 * i + card, card, 0 if kind > 3 else 3, 0 if kind > 3 else 4000, kind)
    add(end - 200 * DAY * 1000, 3004, 3, 9000, 0)  # begun before the range ...
    add(end - 20 * DAY * 1000, 3004, 3, 9000, 0)  # ... so not new in it
    add(end + 5000, 3005, 3, 9000, 1)  # after today: the clock was wrong
    db.execute("delete from revlog")
    db.executemany("insert into revlog values (?,?,?,?,?,?,?,?,?)", list(rows.values()))
    return len(rows)


def cutoff_of(zone, when, rollover):
    """When the day of `when` (its noon) ends there: the next `rollover` o'clock."""
    os.environ["TZ"] = zone
    time.tzset()
    year, month, day = when
    return int(time.mktime((year, month, day + (1 if rollover <= 12 else 0), rollover, 0, 0, 0, 0, -1)))


PLACES = [  # (time zone, a day some weeks after its clock changed, when a day begins)
    ("America/New_York", (2026, 4, 2), 4),
    ("America/New_York", (2026, 11, 20), 0),
    ("Europe/Berlin", (2026, 4, 9), 23),
    ("Asia/Kathmandu", (2026, 6, 1), 4),
    ("Australia/Lord_Howe", (2026, 4, 20), 2),
    ("America/St_Johns", (2026, 3, 30), 12),
    ("Pacific/Auckland", (2026, 10, 12), 4),
    ("Pacific/Kiritimati", (2026, 1, 9), 4),
    ("UTC", (2026, 2, 14), 4),
]
was = os.environ.get("TZ")
for zone, when, rollover in PLACES:
    cutoff = cutoff_of(zone, when, rollover)
    n = fill(cutoff, seed=len(zone) + rollover)
    col, off = collection(cutoff), []
    changed = len({time.localtime(cutoff - i * DAY).tm_gmtoff for i in range(90)}) > 1
    for days in (1, 7, 30, 90, 365):
        then, _ = then_daily(col, days)
        off += [f"{days} days: {name}" for name in differs(then, R.daily(col, days))]
        if days >= 90:
            off += [f"{days} days beside the weeks: {name}" for name in differs(then, weekly(col, days)[0])]
        off += [f"hours of {days}: {name}" for name in differs(then_by_hour(col, days), R.by_hour(col, days))]
    check(f"{zone}, a day from {rollover}:00{', the clock changed' if changed else ''}: each figure of {n} rows", not off, off)

# --- in weeks ---------------------------------------------------------------------------------------------------------------
db.execute("delete from revlog where id = ?", (cutoff - 90 * DAY) * 1000)  # (the millisecond that no range counts)
for days, weeks in ((90, 13), (365, 52)):
    then, (cards, passed) = then_daily(col, weeks * 7)
    _, w = weekly(col, days)

    def by(values):
        return [sum(values[i : i + 7]) for i in range(0, weeks * 7, 7)]

    check(f"{days} days: {weeks} weeks, the last one up to today", len(w.labels) == weeks and w.labels == then["labels"][::7], w.labels)
    check(
        "... the minutes of an average day of each",
        same({k: [m / 7 for m in by(v)] for k, v in then["minutes"].items()}, w.minutes)
        and same([m / 7 for m in by(then["total_minutes"])], w.total_minutes),
        w.total_minutes,
    )
    total = by(then["total_cards"])
    check(
        "... seconds and retention of all its answers, not of its days",
        w.total_cards == total
        and same([share(60 * m, n, 1) for m, n in zip(by(then["total_minutes"]), total)], w.sec_per_card)
        and same([share(p, n, 5) for p, n in zip(by(passed), by(cards["rev"]))], w.retention),
        w.retention,
    )
check("... a week without study has none", 0 in w.total_cards and w.sec_per_card[w.total_cards.index(0)] is None, w.total_cards)

# --- one read, and few rows of it ----------------------------------------------------------------------------------------------
for name, read, most in (
    ("Days, 365 days", lambda: weekly(col, 365), 3 * 366),
    ("Days, 30 days", lambda: R.daily(col, 30), 3 * 31),
    ("Time of Day, 365 days", lambda: R.by_hour(col, 365), 2 * 4 * 24 * 366),
):
    col.asked.clear()
    read()
    answers = db.scalar("select count() from revlog")
    check(f"{name}: one read, added up by the database", len(col.asked) == 1 and col.asked[0][1] <= most and "group by" in col.asked[0][0], col.asked)
    check("... that begins as a read does, for the heat map's store", col.asked[0][0].startswith("select"), col.asked)

# --- Speed as it was ------------------------------------------------------------------------------------------------------------
labels, groups = R.distribution(col, 30)
firsts, bins = V.first_answers(col, (cutoff - 30 * DAY) * 1000), {k: [] for k in R.SPEED_GROUPS}
for rid, cid, kind_sql, ease, ms in then_answers(col, 30):
    kind = V.answer_kind(kind_sql, firsts.get(cid) == rid)
    bins[kind if kind != "rev" else "rev_pass" if ease > 1 else "rev_again"].append(ms / 1000)
check(
    "Speed: the medians and means of the answers themselves",
    all(sorted(groups[k].seconds) == sorted(v) and groups[k].median == sorted(v)[len(v) // 2] for k, v in bins.items()),
)

# --- what is drawn ----------------------------------------------------------------------------------------------------------------
charts.fit(462 - 64, False)
if was is None:
    os.environ.pop("TZ", None)
else:
    os.environ["TZ"] = was
time.tzset()
cutoff = cutoff_of("Europe/Berlin", (2026, 6, 10), 4)
fill(cutoff)
col = collection(cutoff)


def drawn(html):
    """Of each card: its title, its columns' or points' tips, what VoiceOver says, the names under it, its note."""
    out = []
    for part in html.split('<section class="card">')[1:]:
        notes = re.findall(r'<p class="note">(.*?)</p>', part)
        svg = part.split("<svg", 1)[1].split("</svg>")[0]
        out.append(
            types.SimpleNamespace(
                title=re.search("<h2>(.*?)</h2>", part)[1].replace("\u00a0", " "),
                tips=[t.replace("&lt;", "<") for t in re.findall("<title>(.*?)</title>", svg, re.S)],
                said=re.search('aria-label="(.*?)"', svg)[1],
                names=re.findall('class="xlab">(.*?)<', svg),
                note=notes[0] if notes else "",
                keys=re.findall(r"</i>(.*?)</span>", part),
                bars=[tuple(map(float, x)) for x in re.findall(r'<rect x="([\d.]+)" y="[\d.]+" width="([\d.]+)"', svg)],
                lines=re.findall(r'<polyline points="(.*?)"', svg),
                dots=svg.count('class="dot"'),
            )
        )
    return out


month, quarter, year = (drawn(days_tab.html(col, d, 30)) for d in (30, 90, 365))
check("30 days: a day each, as before", [c.title for c in month] == ["Minutes per Day", "Seconds per Answer", "Review Retention"], [c.title for c in month])
check("... each day says what it is", month[0].tips[-1].startswith("Jun 10\nReview: ") and len(month[0].tips) == 30, month[0].tips)
check("... a day off too", month[0].tips[-13] == "May 29\nNo study", month[0].tips[-13])
for name, cards_, weeks in (("90", quarter, 13), ("365", year, 52)):
    check(f"{name} days: every title says that it is by week", all(c.title.endswith(", by Week") for c in cards_), [c.title for c in cards_])
    check(f"... {weeks} bars", len(cards_[0].tips) == weeks and all(t.startswith("Week of ") for t in cards_[0].tips), cards_[0].tips)
    check(
        "... each with its average per day, and the lines with its week's",
        re.fullmatch(r"Week of Jun 4\n\d+m per day(\n(Review|New|Learning): (\d+m|under 1m))+", cards_[0].tips[-1]) is not None
        and re.fullmatch(r"Week of Jun 4\nSeconds per answer: [\d.]+s", cards_[1].tips[-1]) is not None
        and re.fullmatch(r"Week of Jun 4\nRetention: \d+%", cards_[2].tips[-1]) is not None,
        cards_[0].tips[-1], cards_[1].tips[-1], cards_[2].tips[-1],
    )
    check("... the last one is named under it", all(c.names[-1] == "Jun 4" for c in cards_), [c.names for c in cards_])
    check("... the goal is told from the days it was met on", "Goal 30m" in cards_[0].keys and "Goal Met counts days" in cards_[0].note, cards_[0].note, cards_[0].keys)
check("... and without a goal nothing of one", "Goal" not in days_tab.html(col, 365, 0))
tiles_then, _ = then_daily(col, 90)
met = sum(1 for m in tiles_then["total_minutes"] if m >= 30)
html = days_tab.html(col, 90, 30)
check("the Goal Met tile counts the 90 days", f"{met} of 90 days" in html, met)
check("... as the others do", f"{sum(tiles_then['total_cards']):,}</div>" in html and "last 90 days" in html)
off = year[0].tips[-16]
check("a week without study is no bar, and says so to a finger", off == "Week of Feb 19\nNo study", off, year[0].tips)
check("... and a gap in the lines, not a dot each side of it", len(year[1].lines) >= 2 and len(year[1].tips) == 51 and year[1].dots == 1, len(year[1].lines), len(year[1].tips), year[1].dots)
for c in (*month, *quarter, *year):
    check(f"VoiceOver, {c.title}: a sentence", c.said.endswith(".") and ":" not in c.said and " to " in c.said, c.said)
check("... of an average day", re.search(r"The most is \d+m per day, Week of ", year[0].said) is not None, year[0].said)
lone = charts.line_chart([str(i) for i in range(60)], [("A", "rev", [0.8 if i % 9 == 4 or i > 50 else None for i in range(60)])], charts.PERCENT, from_last=True)
check("weeks of study with none beside them: a piece of line each, no row of dots", lone.count("<polyline") == 7 and lone.count('class="dot"') == 1, lone.count("<polyline"))
slot = (398 - 45 - 10) / 13
thick = [float(w) for w in re.findall(r"h([\d.]+)q", days_tab.html(col, 90, 0).split("<svg", 1)[1].split("</svg>")[0])]
check("13 bars are no wall: a third of their room is free", thick and max(thick) + 8 < 0.75 * slot + 8 and min(thick) > 6, slot, set(thick))

# the names under a chart keep apart, whatever is drawn
crowded = []
for content in (238, 329, 398, 938, 1036):
    charts.fit(content, content > 900)
    for days in (30, 90, 365):
        for html in (days_tab.html(col, days, 45), hours_tab.html(col, days, False), hours_tab.html(col, days, True)):
            for svg in re.findall("<svg.*?</svg>", html, re.S):
                wide = float(re.search(r'viewBox="0 0 (\d+)', svg)[1])
                at = [(float(x), width_of(t) / 2) for x, t in re.findall(r'<text x="([\d.]+)" y="[\d.]+" class="xlab">(.*?)<', svg)]
                near = [round(x2 - h2 - x1 - h1, 1) for (x1, h1), (x2, h2) in zip(at, at[1:])]
                if near and min(near) < 6 or any(x + h > wide + 0.1 or x - h < -0.1 for x, h in at):
                    crowded.append((content, days, near))
check("the names under a chart keep apart and on it, at each width", not crowded, crowded)
charts.fit(398, False)
hours = drawn(hours_tab.html(col, 90, False))
check("Time of Day says the hour in full", hours[0].tips[9].startswith("9 AM\n") and hours[0].tips[23].startswith("11 PM\n") and len(hours[0].tips) == 24, hours[0].tips)
check("... also with the 24-hour clock", drawn(hours_tab.html(col, 90, True))[0].tips[21].startswith("21:00\n"))

print(f"{COUNT[0] - len(FAILS)} of {COUNT[0]} passed", FAILS or "")
sys.stdout.flush()
os._exit(bool(FAILS))
