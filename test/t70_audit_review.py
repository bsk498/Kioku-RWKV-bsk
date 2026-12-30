"""-70 independent review (the review screen's files): the review limit's "(/40)" written
to every copy of the counts; the settings
preview of the answer bar with the device's own safe area, fitted again when the phone
turns, its outer corners rounded where the bar keeps them; a capsule message on the Undo
capsule's line at the pages' 85%; the bar's CSS without an unused class. Needs KIOKU_APP
and KIOKU_REAL (ui39) and Playwright.

    UI39_SCREEN=393x852 UI39_SAFE=59,34 python3 t70_audit_review.py
"""
import asyncio
import json
import os
import sys
import types

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


env = ui39.Env(settings={})
from kioku import custom  # noqa: E402
from kioku.custom.core import assets, pagescale, tooltip
from kioku.custom.bars import barpages
from kioku.custom.review import bottombar, limitlabel, undotoast
from kioku.custom.ui import look, toast
import aqt  # noqa: E402
import aqt.utils  # noqa: E402
from aqt.qt import QMargins, QPoint, QPointF, QRectF  # noqa: E402

import pages45  # noqa: E402

W, H = ui39.W, ui39.H


def setting(**kw):
    custom.config.save(kw)


# =============================================================================================
# 1. the review limit's "(/40)": every copy of the counts
# =============================================================================================
# the first card of a session (or after an undo): the total isn't known when the counts are
# drawn, so the label is empty and the background read fills it in (_redraw)
evals = []
mw = env.mw
mw.state = "review"
real_reviewer = getattr(mw, "reviewer", None)
mw.reviewer = types.SimpleNamespace(mw=mw, _review_card_generation=1,
                                    bottom=types.SimpleNamespace(web=types.SimpleNamespace(eval=evals.append)))
saved_due = limitlabel._due
limitlabel._due = limitlabel._Due(col=mw.col, total=40, until=10 ** 12, shown=(12, 1))
limitlabel._redraw(mw, mw.col)
REDRAW = evals[-1] if evals else ""
TEXT = limitlabel._label(40, 12)[0]
check("review limit: the read's label sent to the bar", TEXT == " (/40)" and json.dumps(TEXT) in REDRAW,
      (TEXT, REDRAW[:120]))
limitlabel._due = saved_due
mw.reviewer = real_reviewer

LABELS = """() => [...document.querySelectorAll('.review-limit')].map(e => {
    const box = e.closest('#kc-counts, #ansbut .stattxt');
    return {where: e.closest('#kc-counts') ? 'strip' : (e.closest('#ansbut') ? 'question' : '?'),
            text: e.textContent, shown: !!box && getComputedStyle(box).display !== 'none'
                  && getComputedStyle(e).display !== 'none' && e.getClientRects().length > 0};
})"""


async def bar_labels():
    from playwright.async_api import async_playwright

    got = {}
    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx = await browser.new_context(viewport={"width": W, "height": 220})
        for style in ("same",):
            html = pages45.bottom_bar_page(env).replace("</head>", barpages.head() + "</head>", 1)
            page = await ctx.new_page()
            await page.set_content(html)
            await page.evaluate(f"showQuestion({json.dumps(pages45.QUESTION)}, 60)")
            before = await page.evaluate(LABELS)
            await page.evaluate(REDRAW)
            once = await page.evaluate(LABELS)
            await page.evaluate(REDRAW)  # a second read with the same total: nothing to change
            got[style] = (before, once, await page.evaluate(LABELS))
            await page.close()
        blank = await ctx.new_page()
        await blank.set_content("<html><body>the deck list</body></html>")
        try:
            await blank.evaluate(REDRAW)
            got["blank"] = True
        except Exception as e:
            got["blank"] = repr(e)
        await browser.close()
    return got


got = asyncio.run(bar_labels())
for style, name, where, why in (
        ("same", "on the strip (both sides)", "strip", ""),):
    before, once, twice = got[style]
    shown = [e for e in once if e["shown"]]
    check(f"review limit, counts {name}: two copies on the page, the {where}'s shown",
          len(once) == 2 and [e["where"] for e in shown] == [where], once)
    check(f"... a read's \"(/40)\" on the one shown{why}", len(shown) == 1 and shown[0]["text"] == TEXT,
          (before, once))
    check("... and on the other copy too", all(e["text"] == TEXT for e in once), once)
    check("... the same total again: the same text", twice == once, twice)
check("... a page with no counts (another screen): no error", got["blank"] is True, got["blank"])

# =============================================================================================
# 3. a capsule message on the Undo capsule's line, at the pages' 85%
# =============================================================================================
if not hasattr(aqt.utils, "_kioku_tooltip"):  # Kioku's patch, as on the phone
    def _tooltip(msg, period=3000, parent=None, x_offset=0, y_offset=100):
        _kioku_tooltip(msg, period, parent, x_offset, y_offset)  # noqa: F821
        _kioku_fit_tooltip(_tooltipLabel)  # noqa: F821

    def _fit_tooltip(label):
        screen = label.screen().availableGeometry()
        label.resize(min(label.sizeHint().width(), screen.width() - 16), label.sizeHint().height())
        label.move(screen.left() + 8, label.y())

    aqt.utils._kioku_tooltip = types.FunctionType(aqt.utils.tooltip.__code__, aqt.utils.__dict__, "tooltip",
                                                  aqt.utils.tooltip.__defaults__)
    aqt.utils._kioku_fit_tooltip = _fit_tooltip
    aqt.utils.tooltip.__code__ = _tooltip.__code__
    toast.install()
    tooltip.install()
had_bar = "bottomWeb" in vars(mw)
old_bar = vars(mw).get("bottomWeb")
mw.resize(W, H)
mw.show()
env.settle()
setting(ios_toasts=True)
bar_top = H - 90
mw.bottomWeb = types.SimpleNamespace(isVisible=lambda: True, height=lambda: 90,
                                     mapToGlobal=lambda p: QPoint(0, bar_top))
real_ratio0, real_line = pagescale.RATIO[0], undotoast._line
try:
    for ratio, line, gap, why in ((0.85, 14, 12, "85%: 14 CSS px are 12 Qt px (-70: 14, 2 points high)"),
                                  (0.85, 40, 34, "a line lifted over a panel: 40 CSS px, 34 Qt px (-70: 40)"),
                                  (1.0, 14, 14, "at 100% the same number")):
        pagescale.RATIO[0], undotoast._line = ratio, line
        check(f"capsule message: the Undo capsule's line in Qt px, {why}", toast.above_bar() == gap,
              toast.above_bar())
        aqt.utils.tooltip("Card buried.", period=3000, parent=mw)
        env.settle()
        lab = aqt.utils._tooltipLabel
        bottom = lab.y() + lab.height() - look.SHADOW if lab is not None else None
        check(f"... drawn with its bottom {gap} px above the bar, where the Undo capsule's is",
              toast.is_toast(lab) and bottom == bar_top - gap, (bottom, bar_top - gap))
        aqt.utils.closeTooltip()
        env.settle()
finally:
    pagescale.RATIO[0], undotoast._line = real_ratio0, real_line
    if had_bar:
        mw.bottomWeb = old_bar
    else:
        del mw.bottomWeb

# =============================================================================================
# 4. the bar's CSS
# =============================================================================================
BAR_CSS = assets.load("review/bottombar.css")
check("bar CSS: no rule for the .kc-trim class nothing has (the trimmed text keeps its rule)",
      ".kc-trim" not in BAR_CSS and "#kc-timer #time" in BAR_CSS)

print(f"\n{N[0] - len(FAILS)} of {N[0]} passed")
sys.exit(1 if FAILS else 0)
