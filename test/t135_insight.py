"""-135, Remaining Time:

- The streak: a day that holds only what Set Due Date, Forget or rescheduling wrote to the review log doesn't count.
- Speed › Cards That Take the Most Time: ten to begin with, 50 with Show More, read without another look at the review
  log. At least 3 answers, up to 60 s each, no deleted cards; the start of the question in plain words; a tap opens the
  card in Browse, and Back returns to the dashboard as it was.
- Speed › By Deck: subdecks added up into their top decks, a tap opens and closes one, Time or Weakest (from 50 reviews
  on), cards in a filtered deck in their own. What was open stays open with another range, the order also once the
  window was closed. A deck that is alone begins open, a long list says how many more there are. 380 decks, and names
  of one level.
- Neither that tab nor RWKV Calibration, whose reads of the review log begin with "with", costs Review Heatmap its kept
  answers (custom/system/history.py). A write that begins so does.

The window and its page are the real ones, beside a real collection (board135.py). RT_ADDONS: another copy of the
add-on.

    KIOKU_APP=… KIOKU_REAL=… python3 t135_insight.py
"""

import ast
import glob
import importlib
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = [sys.argv[0]]
sys.path.insert(0, HERE)
FAILS, COUNT = [], [0]


def check(name, ok, *detail):
    COUNT[0] += 1
    print(("ok   " if ok else "FAIL ") + name, *(() if ok else detail), flush=True)
    if not ok:
        FAILS.append(name)


import board135  # noqa: E402
import ui39  # noqa: E402
from anki.collection import Collection  # noqa: E402

DAY = 86400
b = board135.Board()
col = b.col
today = importlib.import_module("rt_rwkv.today")
start_today = col.sched.day_cutoff - DAY


def finish():
    print(f"{COUNT[0] - len(FAILS)} of {COUNT[0]} passed", FAILS or "")
    sys.stdout.flush()
    os._exit(bool(FAILS))


# --- the streak -------------------------------------------------------------------------------------------------------
card = b.cards("Streak", 1)[0]
b.log(card, 0.5, 5000)
for ago in (1.5, 2.5, 3.5):
    b.log(card, ago, 0, 0, 4)  # (Set Due Date)
check(
    "one studied day, three with only rescheduling before it: a streak of 1",
    today.read_streak(col, start_today) == 1,
    today.read_streak(col, start_today),
)
b.log(card, 1.4, 4000)  # (after that day's rows of rescheduling)
b.log(card, 2.6, 4000)
check(
    "... and with an answer beside them on two: 3",
    today.read_streak(col, start_today) == 3,
    today.read_streak(col, start_today),
)
b.log(card, 3.6, 4000, 0, 5)
check("... a row of the kind Rescheduled is no answer either", today.read_streak(col, start_today) == 3)
col.db.execute("delete from revlog where id > ?", start_today * 1000)
b.log(card, 0.5, 0, 0, 4)
check(
    "today only rescheduling: the streak up to yesterday",
    today.read_streak(col, start_today) == 2,
    today.read_streak(col, start_today),
)

big = Collection(os.path.join(board135.folder, "big.anki2"))
span = 900 * DAY * 1000
big.db.execute(
    "with recursive n(i) as (select 1 union all select i + 1 from n where i < 1500000) insert into revlog "
    "select ? - (i * cast(? as integer)) / 1500000, i % 60000, -1, case when i % 50 then 3 else 0 end, 10, 9, 2500, "
    "4000, case when i % 50 then 1 else 4 end from n",
    start_today * 1000 + 5000,
    span,
)
times = []
for _ in range(5):
    began = time.perf_counter()
    streak = today.read_streak(big, start_today)
    times.append(time.perf_counter() - began)
check("1.5 million rows, studied every day: 801 days counted", streak in (800, 801), streak)
check("... in well under a tenth of a second", min(times) < 0.1, times)
print(f"     ({1000 * min(times):.1f} ms)")
big.close()

# --- where the time went ----------------------------------------------------------------------------------------------
revstats = importlib.import_module("rt_rwkv.dashboard.revstats")
check("(the add-on reads by card and by deck)", hasattr(revstats, "spent"))
if FAILS and not hasattr(revstats, "spent"):
    finish()
col.db.execute("delete from revlog")
slow, quick, twice, gone, old = b.cards("Languages::Latin", 5)
for ago in (1, 2, 3, 4):
    b.log(slow, ago, 90000, 1 if ago < 3 else 3)  # (counted as 60 s each)
for ago in (1, 2, 3):
    b.log(quick, ago, 5000)
for ago in (1, 2):
    b.log(twice, ago, 60000)
for ago in range(1, 9):
    b.log(gone, ago, 50000)
for ago in (40, 41, 42, 43):
    b.log(old, ago, 60000)
b.log(quick, 2, 60000, 0, 4)  # (rescheduled: no answer)
col.db.execute("delete from cards where id = ?", gone)
got = revstats.spent(col, 30)
check(
    "the costliest cards: 3 answers or more, 60 s at most each, no deleted one, none from before the range",
    [(c.id, c.answers, c.seconds, c.again) for c in got.cards] == [(slow, 4, 240, 2), (quick, 3, 15, 0)],
    got.cards,
)
check("... and all the time of the range, the deleted card's too", got.seconds == 240 + 15 + 120 + 400, got.seconds)
check("90 days: the older one is among them", [c.id for c in revstats.spent(col, 90).cards] == [slow, old, quick])
check("... two at most, when so many are asked for", len(revstats.spent(col, 90, 2).cards) == 2)

home = col.decks.id("Languages::Greek::Verbs")
cram = col.decks.new_filtered("Cram")
away = b.cards("Languages::Greek::Verbs", 1)[0]
col.db.execute("update cards set did = ?, odid = ? where id = ?", cram, home, away)
for i in range(60):
    b.log(away, 1 + i / 100, 2000, 1 if i % 4 == 0 else 3)
own = b.cards("Languages::Greek", 1)[0]
b.log(own, 1, 7000)
flat = b.cards("Knots", 1)[0]
b.log(flat, 1, 3000)
tree = revstats.spent(col, 30).decks
check(
    "top decks, the one that took the most first; a filtered deck is none",
    [d.path for d in tree] == ["Languages", "Knots"],
    [d.path for d in tree],
)
languages = tree[0]
check(
    "subdecks are added up",
    (languages.answers, languages.seconds) == (4 + 3 + 2 + 60 + 1, 240 + 15 + 120 + 120 + 7),
    languages,
)
check(
    "... and in it, by their time",
    [(d.name, d.answers) for d in languages.inside] == [("Latin", 9), ("Greek", 61)],
    languages.inside,
)
greek = languages.inside[1]
check(
    "a card in a filtered deck counts in its own deck",
    greek.inside[0].path == "Languages::Greek::Verbs" and greek.inside[0].answers == 60,
    greek.inside,
)
check(
    "the deck's own cards have a row beside its subdecks', so that these add up to it",
    [d.name for d in greek.inside] == ["Verbs", "Not in a Subdeck"]
    and sum(d.seconds for d in greek.inside) == greek.seconds,
    greek.inside,
)
check(
    "retention from 50 reviews on",
    greek.inside[0].retention == 0.75 and tree[1].retention is None and languages.inside[0].retention is None,
)

# --- Review Heatmap's kept answers ------------------------------------------------------------------------------------
from kioku.custom.rwkv import rwkvlog  # noqa: E402
from kioku.custom.system import dbreads, history  # noqa: E402

HEATMAP = (
    "SELECT CAST(STRFTIME('%s', id / 1000 - 14400, 'unixepoch', 'localtime', 'start of day') AS int) AS day, "
    "COUNT() FROM revlog GROUP BY day ORDER BY day"
)
keep_s, history.KEEP_S = history.KEEP_S, 0  # (this log is read in no time)


def still_kept(then):
    """Whether what Review Heatmap was given, and the file of it, outlast that."""
    col.db.all(HEATMAP)
    kept = dbreads._history
    kept.changed = True
    kept.save()
    assert kept.entries and os.path.exists(kept.path), "Review Heatmap's read isn't kept"
    then()
    return bool(kept.entries) and os.path.exists(kept.path)


check("the Speed tab's read leaves what is kept for Review Heatmap", still_kept(lambda: revstats.spent(col, 30)))
check("... RWKV Calibration's kind of read too", still_kept(lambda: rwkvlog.read_days(col, start_today * 1000)))
first = "(select min(id) from revlog)"
for write in (
    f"update revlog set ease = 3 where id = {first}",
    f"with old(id) as {first} update revlog set ease = 3 where id in old",
    f"WITH old(id) AS {first}\nDELETE FROM revlog WHERE id IN old",
):
    check(
        f"... but not a write: {' '.join(write.split())[:30]}…", not still_kept(lambda sql=write: col.db.execute(sql))
    )
history.KEEP_S = keep_s

# --- the start of a question ------------------------------------------------------------------------------------------
questions = importlib.import_module("rt_rwkv.dashboard.questions")


def asks(front, model="Basic", fields=(), order=0):
    note = col.new_note(col.models.by_name(model))
    for i, text in enumerate((front, *fields)):
        note.fields[i] = text
    col.add_note(note, col.decks.id("Questions"))
    cid = note.cards()[order].id
    return questions.starts(col, [cid])[cid]


for name, front, text in (
    ("plain", "Why?", "Why?"),
    ("HTML and entities", "<div>A&nbsp;&lt; B</div><div><b>bo</b>ld</div><style>.x{}</style><!-- no -->", "A < B bold"),
    ("an image and words", 'Name it<br><img src="a.png" alt="x">', "Name it [Image]"),
    ("only images", '<img src="a.png"> <img src="b.png">', "[Image]"),
    ("only a sound", "[sound:a.mp3]", "[Sound]"),
    ("a formula", r"\(x^2\) and [$]y[/$]", "x^2 and y"),
    ("nothing", "<br>", "No Text"),
):
    said = asks(front)
    check(f"a question of {name}: {text}", said == text, said)
long = asks("word " * 200)
check("a long one is cut at a word", 90 < len(long) <= 101 and long.endswith("word…"), long)
wide, whole = asks("漢" * 300), asks("x" * 300)
check("... one without spaces in the middle, wide characters counted twice", (len(wide), len(whole)) == (51, 101) and wide[-1] == whole[-1] == "…", wide, whole)
cloze = "{{c1::Paris::city}} is in {{c2::France}}, and {{c3::Lyon {{c1::too}}}}"
note = col.new_note(col.models.by_name("Cloze"))
note.fields[0] = cloze
col.add_note(note, col.decks.id("Questions"))
of = {c.ord: questions.starts(col, [c.id])[c.id] for c in note.cards()}
check(
    "a cloze: its own deletions as gaps, with their hint, the others as text",
    of
    == {0: "[city] is in France, and Lyon […]", 1: "Paris is in […], and Lyon too", 2: "Paris is in France, and […]"},
    of,
)
check("the second card of a note asks its own side", asks("one", "Basic (and reversed card)", ("two",), 1) == "two")
typed = asks("front", "Basic (type in the answer)", ("the answer",))
check("an answer to type isn't given away", typed == "front", typed)
basic = col.models.by_name("Basic")
tagged = col.models.copy(basic)
tagged["name"] = "Tagged"
tagged["tmpls"][0]["qfmt"] = (
    "<script>var a = '{{Back}}';</script>{{Deck}} {{Tags}} {{hint:Back}} {{#Front}}{{edit:Front}}{{/Front}}"
)
col.models.update_dict(tagged)
said = asks("the question", "Tagged", ("secret",))
check("neither the deck's name, the tags nor a hint stand before it", said == "the question", said)
for name, front, asked, text in (
    ("Basic", "{{tts en_US voices=Apple:Front}}<br>{{Front}}", "the question", "the question"),
    ("Basic", "{{Front}}{{tts en_US voices=Apple:Front}}", "the question", "the question"),
    ("Basic", "{{tts en_US voices=Apple:Front}}", "the question", "[Sound]"),
    ("Cloze", "{{tts en_US:cloze:Text}}{{cloze:Text}}", "{{c1::Paris}} is a city", "[…] is a city"),
):
    spoken = col.models.copy(col.models.by_name(name))
    spoken["name"] = f"Spoken {front}"
    spoken["tmpls"][0]["qfmt"] = front
    col.models.update_dict(spoken)
    said = asks(asked, spoken["name"])
    check(f"a field read aloud is a sound only where it isn't shown: {front}", said == text, said)
for field, *wanted in (
    (r"Drug {{c1::\(\frac{1}{x^{2}}\)}} is {{c2::two}}", "Drug […] is two", r"Drug \frac{1}{x^{2}} is […]"),
    (r"{{c1::\[a^{b^{c}}\] or \(d^{e^{f}}\)::\(g^{h^{i}}\)}} is it", r"[g^{h^{i}}] is it"),
    (r"{{c1::\(x^{y^{2}} {{c2::z}}\)}} ends", "[…] ends", r"x^{y^{2}} […] ends"),
    (r"\(\frac{{{c1::a}}}{x^{2}}\) {{c2::b}}", r"\frac{[…]}{x^{2}} b", r"\frac{a}{x^{2}} […]"),
    (r"{{c1::a \( b}} and {{c2::c}}", "[…] and c", "a b and […]"),
    (r"{{c1::[$]x^{2}[/$]}} is it", "[…] is it"),
):
    note = col.new_note(col.models.by_name("Cloze"))
    note.fields[0] = field
    col.add_note(note, col.decks.id("Questions"))
    said = [questions.starts(col, [c.id])[c.id] for c in note.cards()]
    check(f"a formula in a cloze is a whole, with the braces in it: {field}", said == wanted, said)
many = r"\(x^{y^{2}}\) " * 3000
began = time.perf_counter()
questions._hidden("{{c1::" + many + "{{c2::b}} " + many, 1)  # (a deletion that never ends)
took = time.perf_counter() - began
check("... thousands of them are read in no time", took < 0.5, took)
occlusion = [m for m in col.models.all() if any(f["name"] == "Occlusion" for f in m["flds"])]
if not occlusion:
    col.add_image_occlusion_notetype()
    occlusion = [m for m in col.models.all() if any(f["name"] == "Occlusion" for f in m["flds"])]
said = asks(
    "{{c1::image-occlusion:rect:left=.1:top=.2:width=.3:height=.1}}",
    occlusion[0]["name"],
    ('<img src="map.png">', "Rivers"),
)
check("an occlusion: its header and the image, not its shapes", said == "Rivers [Image]", said)

# --- the tab ----------------------------------------------------------------------------------------------------------
for table in ("revlog", "cards", "notes"):
    col.db.execute(f"delete from {table}")
b.studied()
webengine = ui39._load_kioku("webengine")  # (Kioku's own list of its windows, which knows the one in front)
webengine._window_order = webengine._WindowOrder(ui39.app)
b.mw.show()
read, starts = [], questions.starts
questions.starts = lambda col, cards: read.append(list(cards)) or starts(col, cards)
dash = b.open()
page = b.view


def cards_shown():
    return page.locator("#speed-cards [data-card]").count()


def text(where):
    return page.locator(where).inner_text()


check("the page has no error", b.dash.web.errors == [], b.dash.web.errors)
check(
    "ten cards to begin with, and only their questions are read",
    cards_shown() == 10 and [len(r) for r in read] == [10],
    cards_shown(),
    [len(r) for r in read],
)
top = revstats.spent(col, 30)
share = 100 * sum(c.seconds for c in top.cards) / top.seconds
check(
    "one line says what the 50 took",
    f"The top 50 took {share:.0f}% of your study time in the last 30 days." in text("#speed-cards"),
    text("#speed-cards")[:120],
)
first = [page.locator("#speed-cards [data-card]").first.locator(where).inner_text() for where in (".amount", ".also")]
c = top.cards[0]
check(
    "a card: its minutes, and under it its answers, seconds each, and how often Again",
    first
    == [
        f"{int(c.seconds // 60)}m {round(c.seconds) % 60:02d}s",
        f"{c.answers} answers, {c.seconds / c.answers:.1f}s each, {c.again} Again",
    ],
    first,
    c,
)
high = page.evaluate("""() => [...document.querySelectorAll('.items > [role=button]')].filter(e => !e.hidden)
    .map(e => e.getBoundingClientRect().height)""")
check("each row is a finger high (44 points, 52 of the page's at Text Size 85 %)", min(high) >= 52, min(high))
order, log_reads = (
    page.evaluate("[...document.querySelectorAll('#speed-cards [data-card]')].map(e => e.dataset.card)"),
    [],
)
spent = revstats.spent
revstats.spent = lambda *a, **k: log_reads.append(a) or spent(*a, **k)
page.evaluate("window.scrollTo(0, 700)")
b.tap(page.get_by_role("button", name="Show 40 More"))
now = page.evaluate("[...document.querySelectorAll('#speed-cards [data-card]')].map(e => e.dataset.card)")
check(
    "Show 40 More: 50, the ten still first, and no button left",
    len(now) == 50 and now[:10] == order and page.get_by_role("button", name="Show 40 More").count() == 0,
    len(now),
)
check("... without another read of the log", log_reads == [], log_reads)
check("... and the page stays where it was", page.evaluate("scrollY") > 600)

# By Deck
TOPS = ["Biology", "Chess Openings", "Geography", "Guitar Chords", "History of Art", "Japanese"]
rows = b.deck_rows()
check("the top decks alone to begin with", sorted(rows) == TOPS, rows)
japanese = next(d for d in spent(col, 30).decks if d.path == "Japanese")
check(
    "... with their subdecks' figures",
    b.figures("Japanese")[1].startswith(f"{japanese.answers:,} answers, ") and japanese.answers > japanese.inside[0].answers,
    b.figures("Japanese"),
)


def expanded(path):
    return b.deck(path).get_attribute("aria-expanded")


def opened(path):
    """What stands between that row and the next as deep as it."""
    found = b.deck_rows()
    at = found.index(path) + 1
    names = {d.name for d in japanese.inside}
    return found[at : at + sum(1 for f in found[at:] if f in names)]


check(
    "VoiceOver: a deck with subdecks is a button that is closed",
    expanded("Japanese") == "false"
    and b.deck("Japanese").get_attribute("role") == "button"
    and b.deck("Chess Openings").get_attribute("role") is None,
    expanded("Japanese"),
)
b.tap(b.deck("Japanese"))
inside = [d.name for d in japanese.inside]
check(
    "a tap opens it to its subdecks, by their time",
    opened("Japanese") == inside and len(b.deck_rows()) == 6 + len(inside),
    b.deck_rows(),
    inside,
)
check("... and VoiceOver says so", expanded("Japanese") == "true")
b.tap(b.deck("Japanese::Kanji"))
check("... they open to theirs", {"Grade 1", "Grade 2", "Grade 3"} <= set(b.deck_rows()), b.deck_rows())
check(
    "no subdeck's figures stand elsewhere than its deck's",
    page.evaluate("""() => { const at = b => Math.round(b.querySelector('.amount')
    .getBoundingClientRect().right); return at(document.querySelector('[data-id="Japanese"]'))
    === at(document.querySelector('[data-id="Japanese::Kanji::Grade 1"]')); }"""),
)
b.tap(b.deck("Japanese"))
check("a second tap closes it with all in it", sorted(b.deck_rows()) == TOPS, b.deck_rows())
b.tap(b.deck("Japanese"))
check("... opened again, what was open in it is", "Grade 2" in b.deck_rows())

b.tap(page.get_by_role("button", name="Weakest"))
pressed = page.locator('.seg[aria-pressed="true"]').all_inner_texts()
check("VoiceOver: the order chosen is the one pressed", pressed == ["30d", "Weakest"], pressed)
weak = [(d.retention, d.path) for d in spent(col, 30).decks]
wanted = [p for r, p in sorted((r, p) for r, p in weak if r is not None)]
tops = [r for r in b.deck_rows() if r in TOPS]
check(
    "Weakest: the lowest retention first, those with too few reviews after them",
    len(wanted) > 1 and tops[: len(wanted)] == wanted,
    tops,
    weak,
)
check(
    "... and without a number",
    all((b.figures(p)[0] == "–") == (r is None) for r, p in weak) and any(r is None for r, _ in weak),
    weak,
)
check(
    "... subdecks still under their deck",
    opened("Japanese")[0] in inside and set(b.deck_rows()[tops.index("Japanese") :]) >= {"Kanji", "Grade 1"},
    b.deck_rows(),
)
page.locator("#speed-decks").evaluate("e => window.scrollTo(0, 0)")
b.tap(page.get_by_role("button", name="90d"))
check(
    "another range: the same decks open, the same order, all 50 cards",
    "Grade 2" in b.deck_rows()
    and cards_shown() == 50
    and page.locator("#speed-decks").get_attribute("data-by") == "weak",
    b.deck_rows(),
    cards_shown(),
)
check(
    "... which the control shows",
    page.locator(".seg.on").all_inner_texts() == ["90d", "Weakest"]
    and page.locator('.seg[aria-pressed="true"]').all_inner_texts() == ["90d", "Weakest"],
    page.locator(".seg.on").all_inner_texts(),
)

# --- Browse over it ---------------------------------------------------------------------------------------------------
import aqt  # noqa: E402
import browse84  # noqa: E402
from aqt.browser.browser import Browser  # noqa: E402
from aqt.qt import QTimer  # noqa: E402

from kioku.custom.input import edgeback, touch  # noqa: E402

at_once = b.mw.taskman
browser = browse84.opened(b.env)
# (Anki's editor saves in its page, and says so a moment later)
type(browser.editor).call_after_note_saved = lambda self, then, keepFocus=False: QTimer.singleShot(0, then)
browser.closeWithCallback(lambda: None)
b.mw.taskman = at_once
at_once.with_progress = lambda task, on_done=None, *a, **k: at_once.run_in_background(task, on_done)
b.settle()
target = page.locator("#speed-cards [data-card]").nth(6)
target.scroll_into_view_if_needed()
wants, where = int(target.get_attribute("data-card")), page.evaluate("scrollY")
b.tap(target)
window = aqt.dialogs._dialogs["Browser"][1]
check("a tap on a card opens Browse", isinstance(window, Browser) and window.isVisible(), window)
if window is not None:
    found = [window.table._model.get_card(window.table._model.index(i, 0)).id for i in range(window.table.len())]
    check("... on that card alone", found == [wants], found, wants)
    check(
        "... in front, the dashboard still there behind it", touch._front_window() is window and dash.dialog.isVisible()
    )
    done = edgeback.go_back()
    b.settle()
    check(
        "Back closes Browse and the dashboard is in front",
        done and aqt.dialogs._dialogs["Browser"][1] is None and touch._front_window() is dash.dialog,
        done,
    )
    check(
        "... as it was",
        page.evaluate("scrollY") == where and "Grade 2" in b.deck_rows() and dash.tab == "speed",
        page.evaluate("scrollY"),
        where,
    )

dash.dialog.close()
b.settle()
dash.show("speed")
b.settle()
page = b.view
check(
    "the window opened anew: ten cards and closed decks, in the order chosen",
    cards_shown() == 10
    and "Kanji" not in b.deck_rows()
    and page.locator("#speed-decks").get_attribute("data-by") == "weak",
    cards_shown(),
    b.deck_rows(),
)
dash.dialog.close()

# --- how people keep their decks --------------------------------------------------------------------------------------
decks_part = importlib.import_module("rt_rwkv.dashboard.decks_part")


def table_of(by_name, by="time"):
    """That By Deck card on the page."""
    b.dash.web.eval("rtOpen.clear(); rtWhole.clear()")
    b.dash.replace("tab-speed", decks_part.html(revstats.topics(by_name), by))
    b.settle()
    return b.deck_rows()


dash.speed.by = "time"
dash.show("speed")
b.settle()
rows = table_of({"All::Anatomy": [10, 90.0, 5, 5], "All::Physics::Optics": [10, 50.0, 5, 5], "All": [2, 5.0, 0, 0]})
check(
    "one top deck that holds everything: open at once", rows == ["All", "Anatomy", "Physics", "Not in a Subdeck"], rows
)
b.tap(b.deck("All"))
check("... a tap closes it", b.deck_rows() == ["All"], b.deck_rows())
rows = table_of({f"Deck {i:03d}": [10, 1000.0 - i, 60, i % 60] for i in range(370)})
check(
    "370 decks of one level: the first 20, and how many more",
    rows == [f"Deck {i:03d}" for i in range(20)] + ["Show 350 More"],
    rows,
)
left = b.view.evaluate("""() => document.querySelector('#speed-decks .name').getBoundingClientRect().left
    - document.querySelector('.card h2').getBoundingClientRect().left""")
check("... with no room for an arrow that none has", left == 0, left)
b.tap(b.view.get_by_role("button", name="Weakest"))
rows = b.deck_rows()
check(
    "... Weakest has its own first 20",
    rows[:7] == [f"Deck {i:03d}" for i in range(0, 361, 60)][:7] and len(rows) == 21,
    rows,
)
b.tap(b.view.get_by_role("button", name="Show 350 More"))
check(
    "... a tap shows them all",
    len(b.deck_rows()) == 370 and not any(r.startswith("Show") for r in b.deck_rows()),
    len(b.deck_rows()),
)
check("24 decks: no line for four more", len(table_of({f"D{i}": [1, 1.0, 0, 0] for i in range(24)})) == 24)
rows = table_of(
    {"constructor::__proto__": [3, 9.0, 0, 0], 'constructor::a "b" <i>\'': [3, 8.0, 0, 0], "Z": [1, 1.0, 0, 0]}
)
b.tap(b.view.locator("#speed-decks .folds").first)
check(
    "names that mean something to a script or a page are names",
    b.deck_rows() == ["constructor", "__proto__", 'a "b" <i>\'', "Z"],
    b.deck_rows(),
)

many = {
    f"Topic {t:02d}::Part {p}::Chapter {c}": [40, 400.0 + t * p + c, 60, 30 + c]
    for t in range(20)
    for p in range(3)
    for c in range(5)
}
many.update({f"Topic {t:02d}::Part {p}": [4, 40.0, 0, 0] for t in range(20) for p in range(3)})
began = time.perf_counter()
html = decks_part.html(revstats.topics(many), "time")
made = 1000 * (time.perf_counter() - began)
dash.replace("tab-speed", html)
b.settle()
took = b.view.evaluate("""() => { const wait = [];
    const by = (f) => { const t = performance.now();
        f(); document.body.offsetHeight; wait.push(performance.now() - t); };
    const html = document.getElementById('tab-speed').innerHTML; by(() => rtSet('tab-speed', html));
    by(() => document.querySelector('[data-id="Topic 03"]').click()); by(() => rtDecksBy('weak'));
    return wait; }""")
check("380 decks in three levels: made in well under 100 ms", made < 100, made)
check("... on the page, opened and sorted too", max(took) < 150, took)
print(f"     (made in {made:.1f} ms, {len(html) // 1000} KB; put on the page, opened, sorted: ", end="")
print(", ".join(f"{t:.1f}" for t in took), "ms)")
check("... none of it an error", b.dash.web.errors == [], b.dash.web.errors)

# --- each width of the page -------------------------------------------------------------------------------------------
READ = """() => { const off = [], over = [], lines = [];
    for (const list of document.querySelectorAll('.items')) {
        const edge = list.closest('.card').getBoundingClientRect().right - 15;
        if (list.scrollWidth > list.clientWidth) off.push(list.id);
        for (const row of list.children) for (const part of row.querySelectorAll('.words, .amount, .also')) {
            const text = document.createRange(); text.selectNodeContents(part);
            for (const r of text.getClientRects()) {
                if (r.width && (r.right > edge || r.left < 0)) off.push(part.textContent);
                if (r.width) lines.push([part, r]);
            }
        }
    }
    lines.forEach(([p, a], i) => lines.slice(i + 1, i + 12).forEach(([q, b]) => {
        if (p !== q && a.left < b.right && b.left < a.right && a.top + 4 < b.bottom && b.top + 4 < a.bottom)
            over.push(p.textContent + ' | ' + q.textContent);
    }));
    const rows = [...document.querySelectorAll('.items > :not([hidden])')];
    return [innerWidth, off, over, Math.min(...rows.map(r => r.getBoundingClientRect().height))]; }"""
dash._fill("speed")
b.settle()
def widen(width):
    b.dash.web.wide = width
    for _ in range(3):  # (the page says its width, and is drawn for it)
        b.settle()
        b.view.wait_for_timeout(100)


for width, what in ((462, "upright"), (302, "Text Size 130 %"), (1002, "on its side")):
    widen(width)
    at, off, over, lowest = b.view.evaluate(READ)
    check(f"{what} ({width}): no word or number sticks out", at == width and off == [], at, off)
    check("... none stands on another", over == [], over)
    check("... each row is high enough for a finger", lowest >= 52, lowest)
    # an iPhone gives a <button> the height of one line, whatever is in it, and once drew Anki's shadow round each
    b.view.add_style_tag(content="button { height: 1.2em; } .fancy button { box-shadow: 0 0 9px red; }")
    b.view.evaluate("document.body.classList.add('fancy')")
    _, _, over, lowest = b.view.evaluate(READ)
    check("... also with the heights that an iPhone gives buttons", over == [] and lowest >= 52, over, lowest)
    drawn = b.view.evaluate("""() => [...document.querySelectorAll('button:not(.seg.on)')]
        .filter(b => getComputedStyle(b).boxShadow !== 'none').map(b => b.textContent)""")
    check("... and no outline round one", drawn == [], drawn)
    b.view.evaluate("document.head.lastElementChild.remove()")

# --- very large text, deep decks, other scripts ------------------------------------------------------------------------
widen(302)
deep = "Biology::Plant Biology::Metabolism::Photosynthesis::Leaves::Chlorophyll::Fluorescence"
table_of({deep: [60, 3900.0, 60, 40], "Biology::Soils": [60, 3900.0, 60, 40]})
for name in deep.split("::")[:-1]:
    if name in b.deck_rows() and len(b.deck_rows()) < 9:
        row = b.deck("::".join(deep.split("::")[: deep.split("::").index(name) + 1]))
        if row.get_attribute("aria-expanded") == "false":
            b.tap(row)
BROKEN = """() => { const out = [], shown = [...document.querySelectorAll('#speed-decks > :not([hidden]) .name')];
    for (const e of shown) for (const m of e.textContent.matchAll(/\\S+/g)) {
        const r = document.createRange(); r.setStart(e.firstChild, m.index); r.setEnd(e.firstChild, m.index + m[0].length);
        if (new Set([...r.getClientRects()].map(q => Math.round(q.top))).size > 1) out.push(m[0]);
    } return [shown.length, out]; }"""
split = b.view.evaluate(BROKEN)
_, off, over, _ = b.view.evaluate(READ)
check("very large text, a deck in six others: no name is broken, nothing sticks out", split == [8, []] and off == over == [], split, off, over)
widen(246)
split = b.view.evaluate(BROKEN)
_, off, over, _ = b.view.evaluate(READ)
check("... nor in the largest that an iPhone's own setting gives", split == [8, []] and off == over == [], split, off, over)
widen(462)
table_of({"A": [1, 1.0, 0, 0]})
right = b.view.evaluate("""() => { const card = document.createElement('div'); card.className = 'leads'; card.style.width = '300px';
    card.innerHTML = '<div class="item"><div class="words"><span dir="auto">ما هي العضية التي تنتج معظم الطاقة في الخلية الحية وكيف تعمل</span></div></div>';
    document.querySelector('.card').append(card); const w = card.querySelector('.words').getBoundingClientRect(), r = document.createRange();
    r.selectNodeContents(card.querySelector('span')); const lines = [...r.getClientRects()]; card.remove();
    return [lines.length > 1, lines.every(q => Math.abs(q.right - w.right) < 2)]; }""")
check("a question written from right to left begins at the right", right == [True, True], right)

old = []
for path in glob.glob(os.path.join(board135.SRC, "rt_rwkv", "**", "*.py"), recursive=True):
    with open(path, encoding="utf-8") as f:
        try:
            ast.parse(f.read(), feature_version=(3, 9))
        except SyntaxError as e:
            old.append((path, e))
check("Python 3.9 can read all of it", old == [], old)
finish()
