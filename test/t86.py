"""-86: the due counts' and the timer's places (barlayout.py), the counts in the top bar, the picture
they are dragged in, Button Shape. How every arrangement looks on the screen is t85_overlap.py's.
Needs KIOKU_APP and KIOKU_REAL (ui39), and Playwright for the answer bar's page.

    python3 t86.py
"""
import asyncio
import json
import os
import sys
import types

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import paths  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


import pages45  # noqa: E402
import screens84 as scr84  # noqa: E402
import ui39  # noqa: E402

env = ui39.Env(night=False, settings={"pos_timer": "counts"})
import aqt  # noqa: E402
from aqt.qt import QEvent, QPointF  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.review import arranger, barlayout, barsettings, bottombar, roomy, topcounts  # noqa: E402
from kioku.custom.settings import barpicture, controls, lookpreview, painting  # noqa: E402

mw = env.mw
put = lambda **k: kit.config.save(k)  # noqa: E731
RESET = {k: kit.config.DEFAULTS[k] for k in ("counts_at", "timer_at", "counts_at_side", "timer_at_side", "button_shape", "buttons_centered", "bar_style", "strip_counts", "bars_away")}


def fresh(**k):
    put(**{**RESET, **k})


# --- places -------------------------------------------------------------------------------
fresh()
check("as before by default: upright both above; on its side the counts left, the timer right",
      [barlayout.where(i, w) for w in (False, True) for i in ("counts", "timer")] == ["above", "above", "left", "right"])
fresh(bar_style="classic")
check("Classic keeps its line over the buttons on its side too", [barlayout.where(i, True) for i in ("counts", "timer")] == ["above", "above"])
fresh(counts_at="top", timer_at="top", counts_at_side="nonsense")
check("the timer has no place in the top bar; an unknown place is the style's own",
      (barlayout.where("counts", False), barlayout.where("timer", False), barlayout.where("counts", True)) == ("top", "above", "left"))
fresh(counts_at="right", timer_at="left")
live = barsettings.live_settings()
check("the page gets both orientations' places", live["place"]["counts"] == ["right", "left"] and live["place"]["timer"] == ["left", "right"], live["place"])

# --- the counts in the top bar -------------------------------------------------------------
TEXT = """
<span class=new-count>12</span> +
<span class=learn-count>3</span> +
<span class=review-count><u>1&lt;48</u></span><span class=review-limit title="x">/200</span>
"""
made = topcounts.counts_html(TEXT)
check("Anki's counts for the top bar: the figures, the card's queue underlined, spoken as words",
      "<span class=new-count>12</span>" in made and "<u>1&lt;48</u>" in made and "/200" not in made
      and "12 new, 3 learning, 1&lt;48 to review" in made, made)
check("no counts in the deck's options: nothing in the top bar", topcounts.counts_html("") == "")

sent = []
real_web = ui39.WebStub()
mw.toolbarWeb = types.SimpleNamespace(eval=sent.append, height=lambda: 36)
wide = [False]
barlayout.is_wide = lambda: wide[0]
from aqt.reviewer import Reviewer  # noqa: E402

rev = Reviewer.__new__(Reviewer)
rev.mw, rev.card = mw, None
counts = [12, 3, 148]
rev._v3 = types.SimpleNamespace(counts=lambda: (2, list(counts)), queued_cards=types.SimpleNamespace(
    new_count=12, learning_count=3, review_count=148))
rev._review_limit_label = lambda *_a: ("", "")
mw.col.conf["dueCounts"] = True
mw.state = "review"
fresh()
text = rev._remaining()
check("Anki's own text is unchanged", "<span class=review-count><u>148</u></span>" in text, text)
check("counts in the answer bar: the top bar's page is left alone", sent == [])
fresh(counts_at="top")
topcounts.update()
check("placed in the top bar: written there at once", len(sent) == 1 and "148" in sent[0], sent)
rev._remaining()
check("the same counts again: nothing sent", len(sent) == 1)
counts[2] = 147
rev._remaining()
check("a new count: sent once", len(sent) == 2 and "147" in sent[1])
content = []
topcounts._left_tray(content, None)
check("the top bar drawn again keeps them", len(content) == 1 and "147" in content[0], content)

mw.reviewer = types.SimpleNamespace(state="question")
fresh(counts_at="top", bars_away="top")
check("a top bar with the counts in it stays during a review", roomy.wanted() == (False, False), roomy.wanted())
wide[0] = True
check("on its side, where they are in the answer bar, it steps aside", roomy.wanted() == (True, False), roomy.wanted())
topcounts.update()
check("the phone turned: they leave the top bar", len(sent) == 3 and sent[2].endswith('("");'), sent[-1][-40:])
wide[0] = False
topcounts.update()
mw.state = "deckBrowser"
topcounts._state("deckBrowser", "review")
check("the review over: they leave the top bar", len(sent) == 5 and sent[-1].endswith('("");'), len(sent))
fresh(counts_at="top", strip_counts=False)
check("Due Counts off: not in the top bar either", not topcounts.in_top())
mw.toolbarWeb = real_web

# --- shape ---------------------------------------------------------------------------------
seen = {}
for shape in barsettings.SHAPES:
    fresh(button_shape=shape)
    v = barsettings.live_settings()["vars"]
    seen[shape] = [int(v[k][:-2]) for k in barsettings.SHAPE_VARS]
    outer, end = seen[shape][3], seen[shape][1]
    check(f"{shape}: a corner button's corner follows the capsule's, 8 px in", abs(outer - 8 - end) <= 1, seen[shape])
check("each shape squarer than the one before", all(a > b for a, b in zip(seen["round"], seen["medium"]))
      and all(a > b for a, b in zip(seen["medium"], seen["square"])), seen)
fresh(bar_style="classic", button_shape="square")
check("Classic's buttons too", int(barsettings.live_settings()["vars"]["--kc-radius"][:-2]) < kit.config.DEFAULTS["button_radius"])

# --- the picture and its rows ----------------------------------------------------------------
fresh()
prefs = env.preferences()
env.settle()
tab, nav = prefs.kioku_phone, prefs.kioku_nav
applied = []
real_apply = controls.apply_change
controls.apply_change = lambda keys: (applied.append(set(keys)), real_apply(keys))
tab.go("Layout")
env.settle()
pictures = {p.wide: p for p, _f in tab.previews if isinstance(p, arranger.Arranger)}
check("a picture for each orientation", set(pictures) == {False, True})

def touch(widget, *points):
    """A finger's down, moves and up, as the widget gets them."""
    took = None
    kinds = [QEvent.Type.TouchBegin] + [QEvent.Type.TouchUpdate] * (len(points) - 1) + [QEvent.Type.TouchEnd]
    for kind, at in zip(kinds, (*points, points[-1])):
        said = []
        e = types.SimpleNamespace(type=lambda k=kind: k, points=lambda at=at: [types.SimpleNamespace(position=lambda: at)],
                                  setAccepted=said.append, accept=lambda: said.append(True))
        got = widget.event(e)
        took = got if took is None else took
        widget.grab()
        if not took:
            return False
    return took


for wide_, item, place in ((False, "counts", "top"), (False, "counts", "left"), (False, "timer", "right"), (True, "counts", "right"),
                           (True, "timer", "left"), (True, "counts", "above"), (True, "counts", "top")):
    a = pictures[wide_]
    start, slot = a.chips()[item].center(), a.slots()[place].center()
    took = touch(a, start, (start + slot) / 2, slot + QPointF(6, 4))
    key = barlayout.key(item, wide_)
    row = tab.widgets[key + "_row"]
    check(f"{'side' if wide_ else 'upright'}: {item} dragged to {place}: saved, and its row says so",
          took and kit.config.settings()[key] == place and row.value() == place and key in applied[-1], (took, kit.config.settings()[key], row.value()))
a = pictures[False]
before = dict(a.at)
check("a touch beside them is left to the page's scrolling", touch(a, a.screen().center(), a.screen().center() + QPointF(0, 40)) is False and a.at == before)
c0 = a.chips()["timer"].center()
n = len(applied)
touch(a, c0, c0 + QPointF(3, 2))
check("let go where it was: nothing saved", len(applied) == n)
tab.widgets["counts_at_row"].set_value("above")
tab.changed_all({"counts_at": "above"})
check("a row's choice moves it in the picture", pictures[False].at["counts"] == "above", pictures[False].at)
put(strip_counts=False)
tab.sync_previews()
check("Due Counts off: not in the picture", "counts" not in pictures[False].at)
bad = []
for style in ("capsule", "classic"):
    for c_at in barlayout.PLACES:
        for t_at in barlayout.places("timer"):
            fresh(bar_style=style, counts_at=c_at, timer_at=t_at, counts_at_side=c_at, timer_at_side=t_at)
            for picture in (*pictures.values(), lookpreview.BarPreview(), lookpreview.LookPreview()):
                try:
                    from aqt.qt import QImage, QPainter

                    picture.resize(360, picture.height())
                    if isinstance(picture, arranger.Arranger):
                        picture.refresh()
                    img = QImage(360, 300, QImage.Format.Format_ARGB32)
                    p = QPainter(img)
                    if hasattr(picture, "_paint"):
                        picture._paint(p)
                    else:
                        w = 1002 if t_at == "left" else 462
                        barpicture.AnswerBar(barsettings.live_settings(), w).paint(p, 0, 0, painting.colours())
                    p.end()
                except Exception as e:  # noqa: BLE001
                    bad.append((style, c_at, t_at, type(picture).__name__, repr(e)))
check("every arrangement can be drawn in every picture", not bad, bad[:3])


# --- the answer bar's page ---------------------------------------------------------------------
async def pages():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        scr84.W, scr84.H, scr84.SAFE_TOP = 1002, 462, 0
        fresh(counts_at="right", counts_at_side="left", button_shape="round")
        s = scr84.Screens(False, {"pos_timer": "counts", "counts_at": "right", "counts_at_side": "left"})
        html = s.answer_bar()
        ctx = await browser.new_context(viewport={"width": 1002, "height": 120})
        pg = await ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        await pg.set_content("<script>window.pycmd = window.bridgeCommand = () => false;</script>" + html)
        show = f"showQuestion({json.dumps(pages45.QUESTION)}, 60); showAnswer({json.dumps(pages45.answer_buttons())});"
        await pg.evaluate(show)
        await pg.wait_for_timeout(200)
        where = """() => { const z = document.querySelector('#kc-counts').closest('.kc-zone, #kc-center, #kc-away').id;
            const m = document.querySelector('#middle').getBoundingClientRect(); return [z, (m.left + m.right) / 2 - innerWidth / 2,
            m.left, document.querySelector('#kc-bar').offsetHeight]; }"""
        got = await pg.evaluate(where)
        check("on its side: at the left, the buttons centred", got[0] == "kc-l" and abs(got[1]) < 1, got)
        left = got[2]
        fewer = pages45.QUESTION.replace("148", "9")
        await pg.evaluate(f"showQuestion({json.dumps(fewer)}, 60)")
        await pg.wait_for_timeout(100)
        got = await pg.evaluate(where)
        check("fewer digits: the buttons stay where they are", abs(got[2] - left) < 0.5, (got, left))
        more = pages45.QUESTION.replace("148", "14812")
        await pg.evaluate(f"showQuestion({json.dumps(more)}, 60)")
        await pg.wait_for_timeout(100)
        got = await pg.evaluate(where)
        check("more digits: they make room, still centred", got[2] > left + 5 and abs(got[1]) < 1, (got, left))
        await pg.set_viewport_size({"width": 462, "height": 120})
        await pg.wait_for_timeout(100)
        got = await pg.evaluate(where)
        check("turned upright, with nothing from Python: at the right", got[0] == "kc-r", got)
        tall = got[3]
        await pg.set_viewport_size({"width": 1002, "height": 120})

        async def live(**k):
            fresh(**k)
            await pg.evaluate(bottombar._apply_js(barsettings.live_settings()))
            await pg.wait_for_timeout(100)
            return await pg.evaluate(where)

        one = (await live())[3]
        over = await live(counts_at_side="above")
        check("above on its side: a line more, over the buttons", over[0] == "kc-center" and one + 20 < over[3], (one, over))
        top = await live(counts_at_side="top")
        check("in the top bar: gone from here, and no empty line left", top[0] == "kc-away" and top[3] == one, (top, one))
        off = await live(counts_at_side="above", strip_counts=False)
        check("off: no empty line either", off[0] == "kc-away" and off[3] == one, off)
        free = await live(buttons_centered=False)
        check("Center the Buttons off: they take the room there is", abs(free[1]) > 5, free)
        check("no error in the page", not errors, errors)
        assert tall
        await browser.close()


asyncio.run(pages())
print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.exit(1 if FAILS else 0)
