"""-124: less work at the moments someone waits: Python's memory clean-up not as Kioku comes back (gcquiet.py), Preferences without its
style sheet while the web page draws Settings (prefswindow.dress), the deck list's rows taken apart only where they differ (inplace.py),
and the heatmap's check in one walk of the cards (history.py). Browse's two style sheets in one go are in t124.py.

    KIOKU_APP=… KIOKU_REAL=… python3 t124_work.py
"""
import os
import random
import re
import sys
import types

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
FAILS, COUNT = [], [0]


def check(name, ok, detail=""):
    COUNT[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


import web94  # noqa: E402

web94.FakeWeb.motion = "reduce"
bench = web94.Bench(settings={"web_settings": True, "keep_prefs": False})
env, app, mw = bench.env, web94.app, bench.env.mw
import aqt  # noqa: E402
import kioku  # noqa: E402
import kioku.windows as windows  # noqa: E402
from aqt.preferences import Preferences  # noqa: E402
from aqt.qt import QColor, QGuiApplication, QLabel, QPalette, Qt  # noqa: E402
from aqt.theme import Theme, theme_manager  # noqa: E402
from kioku.custom.decks import pageparts  # noqa: E402
from kioku.custom.settings import prefswindow, unseen, webprefs  # noqa: E402
from kioku.custom.system import gcquiet, history  # noqa: E402
from kioku.custom.ui import look  # noqa: E402

# --- the 15-minute clean-up: every order iOS may tell things in ----------------------------------------------------------------------
State = Qt.ApplicationState
now, ran, shots = [State.ApplicationActive], [], []
ankis = gcquiet._ankis
real_mw, real_state, real_full = aqt.mw, QGuiApplication.applicationState, ankis.full
QGuiApplication.applicationState = staticmethod(lambda: now[0])
ankis.full = lambda why: (vars(ankis).update(due_since=None), ran.append(why))


def goes(state):
    now[0] = state
    gcquiet._app_state(state)


def away():
    for state in (State.ApplicationInactive, State.ApplicationHidden, State.ApplicationSuspended):
        goes(state)


for screen in ("review", "deckBrowser"):
    aqt.mw = types.SimpleNamespace(state=screen, progress=types.SimpleNamespace(single_shot=lambda ms, f, *a: shots.append(f)))
    for order in ("before any event", "after Inactive", "without an Inactive"):
        now[0] = State.ApplicationActive
        ankis.due_since, ankis.in_front = None, True
        ran.clear()
        away()
        if order == "before any event":
            ankis.ask()
        if order != "without an Inactive":
            goes(State.ApplicationInactive)
        if order != "before any event":
            ankis.ask()
        goes(State.ApplicationActive)
        back = list(ran)
        goes(State.ApplicationInactive)
        check(f"clean-up due while away, back to {screen}, the timer {order}: not then, but at the next leave", back == [] and len(ran) == 1,
              (back, ran))
aqt.mw = types.SimpleNamespace(state="review", progress=types.SimpleNamespace(single_shot=lambda ms, f, *a: shots.append(f)))
now[0] = State.ApplicationActive
ankis.due_since, ankis.in_front = None, True
ran.clear()
ankis.ask()
check("clean-up due during a review: waits, as before", ran == [] and ankis.due_since is not None)
aqt.mw.state = "overview"
gcquiet._state_changed("overview", "review")
[f() for f in shots]
check("... until the review is over", len(ran) == 1, ran)
ankis.ask()
check("clean-up due on another screen in front: at once, as before", len(ran) == 2, ran)
aqt.mw, QGuiApplication.applicationState, ankis.full = real_mw, real_state, real_full

# --- the heatmap's check --------------------------------------------------------------------------------------------------------------
db = env.mw.col.db
for i in range(8):
    note = env.mw.col.new_note(env.mw.col.models.by_name("Basic"))
    note["Front"] = f"heat {i}"
    env.mw.col.add_note(note, env.mw.col.decks.id("Three" if i < 3 else "Five"))
decks = db.list("select distinct did from cards")
sql = ("SELECT CAST(STRFTIME('%s', id / 1000 - 14400, 'unixepoch', 'localtime', 'start of day') AS int) AS day, COUNT() FROM revlog "
       "WHERE cid IN (SELECT id FROM cards WHERE did IN ({})) GROUP BY day ORDER BY day")
for name, dids in (("every deck", decks), ("one deck", decks[:1]), ("a deck without cards", [99])):
    ids = ",".join(map(str, dids))
    shape = history.shape_of(sql.format(ids))
    got = shape and history.History()._look(db, lambda db, q, *args, first_row_only=False: db.all(q, *args), shape, 0)[3]
    want = db.all(f"select (select count() from cards where did in ({ids})), (select sum(id) from cards where did in ({ids}))")[0]
    check(f"heatmap, {name}: the same number and sum as two walks, in one", shape and list(got) == list(want) and bool(want[0]) == (dids != [99])
          and shape.cards.count("from cards") == 1, (shape, got, want))

# --- the deck list's rows -------------------------------------------------------------------------------------------------------------
KINDS = ("new", "learn", "review")


def row(did, name, counts, now_=False):
    spans = "".join(f'<td><span id="deck-{did}-{k}" class="{k}-count" title="{n} {k}">{n}</span></td>' for k, n in zip(KINDS, counts))
    return f"<tr class='deck{' current' if now_ else ''}' id='{did}'><td>{name}</td>{spans}</tr>"


def text(rows, current):
    return "".join(row(d, n, c, d == current) for d, n, c in rows)


SPAN = re.compile(r'<span id="(deck-\d+-[a-z-]+)" class="([^"]*)"(?: title="([^"]*)")?>([^<]*)</span>')


def plainly(a, b, at_b, stale):
    """What must be told of rows both lists have, every row taken apart."""
    swap, counts = [], []
    for i, j in at_b:
        bare = [SPAN.sub("", re.sub("^<tr class='deck( current)?'", "", r)) for r in (a[i], b[j])]
        if bare[0] != bare[1]:
            swap.append([i, b[j]])
        elif stale or SPAN.findall(a[i]) != SPAN.findall(b[j]):
            counts += [c for c in SPAN.findall(b[j]) if stale or c not in SPAN.findall(a[i])]
    return swap, counts


random.seed(124)
wrong, seen = [], {"swap": 0, "counts": 0, "cut": 0, "current": 0}
for turn in range(3000):
    rows = [(i, f"Deck {i}", tuple(random.randrange(3) for _ in KINDS)) for i in random.sample(range(1, 60), random.randrange(1, 14))]
    after = [(d, n + random.choice(("", "", "", "", " b")), tuple(random.choice((x, x, x, x + 1)) for x in c)) for d, n, c in rows]
    if random.random() < .3:
        after.pop(random.randrange(len(after)))
    if random.random() < .2:
        after.insert(random.randrange(len(after) + 1), (77, "New one", (0, 0, 0)))
    one, two = random.choice(rows)[0], (random.choice(after)[0] if after else 0)
    old = types.SimpleNamespace(rows=text(rows, one), stale=random.random() < .3)
    new = types.SimpleNamespace(rows=text(after, two if random.random() < .3 else one), stale=False)
    said = pageparts.rows_differ(old, new) or {}
    a, b = ([r[0] for r in t] for t in (rows, after))
    at = next((k for k in range(min(len(a), len(b))) if a[k] != b[k]), min(len(a), len(b)))
    end = next((k for k in range(min(len(a), len(b)) - at) if a[-1 - k] != b[-1 - k]), min(len(a), len(b)) - at)
    both = [(k, k) for k in range(at)] + [(len(a) - k, len(b) - k) for k in range(end, 0, -1)]
    split = lambda t: ["<tr class='deck" + r for r in t.split("<tr class='deck")[1:]]  # noqa: E731
    want = ([], []) if old.rows == new.rows and not old.stale else plainly(split(old.rows), split(new.rows), both, old.stale)
    for key in seen:
        seen[key] += key in said
    if ([list(s) for s in said.get("swap", [])], list(said.get("counts", []))) != want or ("cut" in said) != (at + end < max(len(a), len(b))):
        wrong.append((turn, said, want))
check("deck list: what differs is what taking every row apart gives", not wrong and min(seen.values()) > 100, (len(wrong), wrong[:1], seen))

# --- Preferences ----------------------------------------------------------------------------------------------------------------------


def no_web(prefs):
    holder = QLabel("x")
    prefs.form.labsTab.layout().addWidget(holder)
    prefs.web = types.SimpleNamespace(cleanup=lambda: None, eval=lambda *a: None)


Preferences._setup_webview = no_web
kioku.background = types.SimpleNamespace(refresh=lambda *_a: None)
mw.resize(393, 852)
mw.show()


def spin(n=6):
    for _ in range(n):
        app.processEvents()


def turn_to(night):
    mw.pm.set_theme(Theme.DARK if night else Theme.LIGHT)
    theme_manager.apply_style()
    spin()


turn_to(False)
prefs = Preferences(mw)
spin()
ground = lambda w: w.palette().color(QPalette.ColorRole.Window).name()  # noqa: E731
check("Settings on the web page: no style sheet for the widgets behind it, its ground iOS's",
      prefs.styleSheet() == "" and prefs.kioku_nav.web.shown and ground(prefs) == QColor(look.palette(False)["bg"]).name(),
      (len(prefs.styleSheet()), prefs.kioku_nav.web.shown, ground(prefs)))
turn_to(True)
check("... after the theme turns dark too", prefs.styleSheet() == "" and ground(prefs) == QColor(look.palette(True)["bg"]).name(),
      (len(prefs.styleSheet()), ground(prefs)))
bar = prefs.kioku_nav.bar.widget
check("... and the bar's title has the theme's color", bar is None or look.palette(True)["fg"] in bar.styleSheet(), bar and bar.styleSheet())
back = prefs.kioku_nav.bar.back
back.setProperty("kcChevronBack", "false")  # (as navbar.unstyle leaves it with Windows off)
back.setStyleSheet("")
back.style().unpolish(back)
back.style().polish(back)
back.ensurePolished()
check("... and with Windows off its Back is iOS's blue text, as with the whole sheet", back.font().pixelSize() == 17
      and back.palette().color(QPalette.ColorRole.ButtonText).name() == QColor(look.palette(True)["accent"]).name(),
      (back.font().pixelSize(), back.palette().color(QPalette.ColorRole.ButtonText).name()))
unseen.show(prefs)
check("widgets of it about to be seen: the whole sheet", prefs.styleSheet() == prefswindow.prefs_sheet(True), len(prefs.styleSheet()))
turn_to(False)
check("... which then follows the theme", prefs.styleSheet() == prefswindow.prefs_sheet(False), len(prefs.styleSheet()))
webprefs.release(prefs)
prefs.close()
spin()

print(f"{COUNT[0] - len(FAILS)}/{COUNT[0]} passed", FAILS or "", flush=True)
os._exit(1 if FAILS else 0)
