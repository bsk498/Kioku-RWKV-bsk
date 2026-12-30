"""-64: sharp windows (pagescale), the usage drop-down (usagepop), the readout's
size, the answer bar's rounded corners. Needs KIOKU_APP (ui39).

    python3 t64.py
"""
import os
import sys

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui39  # noqa: E402
import old84  # noqa: E402

old84.look(bar_style="classic")

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


env = ui39.Env(night=False)
import kioku.custom as custom  # noqa: E402
from kioku.custom.core import assets, pagescale  # noqa: E402
from kioku.custom.usage import monitor as mon, readout, usagepop  # noqa: E402

# --- pagescale: a page's px in Qt's, with Text Size zooming the pages
from aqt.webview import AnkiWebView  # noqa: E402

calls = []
orig_eval = AnkiWebView.evalWithCallback
try:
    AnkiWebView.evalWithCallback = lambda self, js, cb: calls.append(js)
    pagescale.install()
    pagescale.RATIO[0] = 0.85

    class FakeWeb:
        def width(self):
            return 393
    AnkiWebView.evalWithCallback(FakeWeb(), "document.documentElement.offsetHeight", None)
    AnkiWebView.evalWithCallback(FakeWeb(), "1+1", None)
    check("height asked in the page's own Qt px", "Math.round(h*f)" in calls[0] and "0.85" in calls[0] and calls[1] == "1+1", calls)
    check("page_to_qt by the page's scale", pagescale.page_to_qt(100, 462, FakeWeb()) == 85,
          pagescale.page_to_qt(100, 462, FakeWeb()))
    check("to_qt rounds", pagescale.to_qt(47) == 40, pagescale.to_qt(47))
finally:
    AnkiWebView.evalWithCallback = orig_eval
    pagescale.RATIO[0] = 1.0

# --- the readout: top-bar text size, a link to the drop-down
check("readout at the top bar's text size", "var(--kc-top-text, 14px)" in assets.load("usage/readout.css"))
custom.config.save({"usage_bar": "cpu", "topbar": True})


class TB:
    link_handlers = {}


content = []
readout._right_tray(content, TB)
html = "".join(content)
tapped, real_show = [], usagepop.show
usagepop.show = lambda: tapped.append("shown")
TB.link_handlers["kcusage"]()
usagepop.show = real_show
check("readout is a link to the graphs", "pycmd('kcusage')" in html and tapped == ["shown"], html[-200:])

# --- the drop-down: watches only while open
import aqt  # noqa: E402

menu = usagepop.DropDown(aqt.mw)
before = mon.monitor.watchers
menu.aboutToShow.emit()
check("open: sampling on", mon.monitor.watchers == before + 1)
menu.aboutToHide.emit()
check("closed: sampling off", mon.monitor.watchers == before)
texts = [a.text() for a in menu.actions()]
check("Settings row (-88: its own list, no page)", "Settings\t›" in texts, texts)


print(f"\n{N[0] - len(FAILS)} of {N[0]} passed")
sys.exit(1 if FAILS else 0)
