"""-79: Text Size (textsize.py), the page's colour for the bars (pagecolour.py), the
smaller Undo capsule, the heatmap's rounded calendar. (The opening screen's 2 s and its wait for
the pages: t76.) Needs KIOKU_APP and KIOKU_REAL (ui39);

    python3 t79.py [shots-folder]
"""
import os
import sys
import types

OUT = sys.argv[1] if len(sys.argv) > 1 else ""
sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


env = ui39.Env(night=False)
from aqt.qt import QLabel, QMargins, QWidget  # noqa: E402

import kioku.custom as custom  # noqa: E402
from kioku.custom.core import assets, pagescale  # noqa: E402
from kioku.custom.bars import barpages, pagecolour  # noqa: E402
from kioku.custom.review import undotoast  # noqa: E402
from kioku.custom.settings import migrate  # noqa: E402
from kioku.custom.system import heatmap  # noqa: E402
from kioku.custom.ui import textsize  # noqa: E402

# --- Text Size --------------------------------------------------------------------------------
check("Text Size 85% by default, a row (Phone › Look)", custom.config.DEFAULTS["text_size"] == "85"
      and "text_size" not in migrate.NO_ROW and "85" in textsize.CHOICES)
check("85% asked: 0.85", textsize._wanted({custom.config.KEY: {}}) == 0.85)
check("100% asked: nothing changes", textsize._wanted({custom.config.KEY: {"text_size": "100"}}) == 1.0)
check("All Phone Changes off: nothing changes", textsize._wanted({custom.config.KEY: {"enabled": False}}) == 1.0)
check("a stored value out of range: nothing changes", textsize._wanted({custom.config.KEY: {"text_size": "40"}}) == 1.0)

saved = textsize.FACTOR[0]
textsize.FACTOR[0] = 0.85
sheet = "QLabel { font-size: 17px; padding: 4px 16px; } QLabel#x { font-size: 12pt; min-height: 44px; }"
scaled = textsize.scale_sheet(sheet)
check("a sheet's font sizes scaled, px whole (Qt's rule), pt to two places",
      "font-size: 14px" in scaled and "font-size: 10.20pt" in scaled, scaled)
check("a sheet's other lengths left alone (rows and taps at iOS's sizes)",
      "padding: 4px 16px" in scaled and "min-height: 44px" in scaled, scaled)
check("painted text: px()", textsize.px(17) == 14 and textsize.px(1) == 1)
textsize._wrap_qt()
lab = QLabel("x")
lab.setStyleSheet("QLabel { font-size: 20px; }")
lab.ensurePolished()
check("a widget's sheet drawn at Text Size", lab.font().pixelSize() == 17, lab.font().pixelSize())
check("styleSheet() gives back the sheet as set", lab.styleSheet() == "QLabel { font-size: 20px; }", lab.styleSheet())
lab.setStyleSheet(lab.styleSheet() + " QLabel { color: red; }")
lab.ensurePolished()
check("adding to a sheet doesn't scale it twice", lab.font().pixelSize() == 17, lab.font().pixelSize())
check("only wrapped once", getattr(QWidget.setStyleSheet, "_kc_text", False))
textsize._wrap_qt()
check("a second wrap is a no-op", QWidget.setStyleSheet.__defaults__ is not None
      and not getattr(QWidget.setStyleSheet.__defaults__[0], "_kc_text", False))
textsize.FACTOR[0] = saved

# the pages' zoom and the ratio
import kioku.webengine as webengine  # noqa: E402

if not hasattr(webengine, "UI_SCALE"):
    webengine.UI_SCALE = 1.0  # (the stand-in has none)

saved_ratio, saved_scale, saved_env = pagescale.RATIO[0], webengine.UI_SCALE, os.environ.get("QT_SCALE_FACTOR")
try:
    textsize.FACTOR[0], pagescale.RATIO[0] = 0.85, 1.0
    os.environ["QT_SCALE_FACTOR"] = "1"
    pagescale._settle_ratio()
    check("pages at 85%, Qt at 100%: page px are 0.85 Qt px", abs(pagescale.RATIO[0] - 0.85) < 1e-6, pagescale.RATIO[0])
    m = textsize.scale_margins(QMargins(0, 59, 0, 34))
    check("Kioku's safe area in the pages' px (59 Qt px is 69 page px)", (m.top(), m.bottom()) == (69, 40), (m.top(), m.bottom()))
    check("screen edges too", textsize.scale_insets({"left": 0, "bottom": 34}) == {"left": 0, "bottom": 40})
    check("a bar's height from its page: page px to Qt px", pagescale.to_qt(46) == 39, pagescale.to_qt(46))
    textsize.FACTOR[0], pagescale.RATIO[0] = 0.85, 0.85  # Sharp's Qt at 100% asked, Anki's start made it 85%
    os.environ["QT_SCALE_FACTOR"] = "0.85"
    pagescale._settle_ratio()
    check("interface size 85% (Sharp asked) and Text Size 85%: 0.85", abs(pagescale.RATIO[0] - 0.85) < 1e-6, pagescale.RATIO[0])
    textsize.FACTOR[0], pagescale.RATIO[0] = 1.0, 1.0
    os.environ["QT_SCALE_FACTOR"] = "0.85"
    pagescale._settle_ratio()
    check("interface size 85% and Text Size 100%: as before (1.0)", pagescale.RATIO[0] == 1.0, pagescale.RATIO[0])
    os.environ["QT_SCALE_FACTOR"] = "1"
    pagescale._settle_ratio()
    check("100% and 100%: 1.0", pagescale.RATIO[0] == 1.0)
    check("at 1.0 the safe area is left as Kioku gives it", textsize.scale_margins(QMargins(0, 59, 0, 34)).top() == 59)
finally:
    pagescale.RATIO[0], webengine.UI_SCALE, textsize.FACTOR[0] = saved_ratio, saved_scale, 1.0
    if saved_env is None:
        os.environ.pop("QT_SCALE_FACTOR", None)
    else:
        os.environ["QT_SCALE_FACTOR"] = saved_env

# Kioku's own (the stand-in package has neither): the scripts as Kioku makes them, in Qt px
windows = types.ModuleType("kioku.windows")
windows._safe_area_js = lambda m: "".join(f"s.setProperty('--kioku-safe-{k}','{v}px');" for k, v in (
    ("top", m.top()), ("right", m.right()), ("bottom", m.bottom()), ("left", m.left())))
screenedges = types.ModuleType("kioku.screenedges")
screenedges.padding_css = lambda insets: " ".join(f"padding-{k}: {v}px;" for k, v in insets.items())
screenedges._update_js = lambda insets: " ".join(f"'{k}','{v}px'" for k, v in insets.items())
sys.modules["kioku.windows"], sys.modules["kioku.screenedges"] = windows, screenedges
import kioku  # noqa: E402

kioku.windows, kioku.screenedges = windows, screenedges

textsize._wrap_safe_area()
textsize._wrap_edges()
check("Kioku's safe-area scripts converted", all(
    getattr(f, "_kc_by", "").startswith("kioku.custom.ui.textsize")
    for f in (windows._safe_area_js, screenedges._update_js, screenedges.padding_css)))
pagescale.RATIO[0] = 0.85
check("the safe-area script carries page px", "'69px'" in windows._safe_area_js(QMargins(0, 59, 0, 34)),
      windows._safe_area_js(QMargins(0, 59, 0, 34))[:160])
pagescale.RATIO[0] = saved_ratio

# --- smaller Undo capsule, rounded heatmap ------------------------------------------------------
check("the Undo capsule smaller (34 px, 14 px text)", "height: 34px" in assets.load("review/undotoast.css") and "500 14px" in assets.load("review/undotoast.css"))
check("the heatmap in a rounded card, its days rounded (-99)", "border-radius: 26px" in heatmap.look() and "rx: 2px" in heatmap.look())
check("no rounded corners setting any more (-87)", "corners" not in custom.config.DEFAULTS and "corners" not in migrate.NO_ROW)


# --- pagecolour.py (-87: only the page's colour for the capsules; Classic's bars are straight, t87) ---
pagecolour.page.colour = ""
check("no colour read: none set", "--kc-corner-page" not in barpages.look_js())
check("colours checked (nothing but a colour reaches a bar)",
      pagecolour.clean("rgb(1, 2, 3)") == "rgb(1, 2, 3)" and pagecolour.clean("red');alert(1)//") == "")
card_page = types.SimpleNamespace(head="")
pagecolour._page_content(card_page, type("Reviewer", (), {})())
check("the type-in field rounded in the card's page", "#typeans" in card_page.head)
pushed = []
saved_push, pagecolour._tell = pagecolour._tell, lambda *_bars: pushed.append(pagecolour.page.colour)
pagecolour.page.colour = "rgb(242, 242, 247)"
pagecolour.card_colour((242, 242, 247))
pagecolour.card_colour((255, 250, 240))
pagecolour.card_colour((255, 250, 240))
pagecolour._tell = saved_push
check("a card's own colour: the bars follow when it changes, once", pushed == ["rgb(255, 250, 240)"], pushed)

print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.exit(1 if FAILS else 0)
