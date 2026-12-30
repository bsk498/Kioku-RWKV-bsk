"""Kioku measures the answer bar again 300 ms after a height it took for too tall: that ask has to measure, also where
the bar's page has said its height itself (since -88), or the bar keeps its old height until the next card.

    python3 t57_remeasure.py ../custom
"""
import sys, types
kit=sys.argv[1]
# minimal stubs
aqt=types.ModuleType("aqt"); aqt.mw=types.SimpleNamespace(state="review", pm=None)
qt=types.ModuleType("aqt.qt"); qt.QWIDGETSIZE_MAX=16777215
gh=types.ModuleType("aqt.gui_hooks")
sys.modules.update({"aqt":aqt,"aqt.qt":qt,"aqt.gui_hooks":gh}); aqt.gui_hooks=gh
sys.path.insert(0,kit+"/..")
import importlib; custom=importlib.import_module("custom")
custom.config.settings=lambda: {**custom.config.DEFAULTS}
import custom.system.barmeasure as barmeasure


class Web:
    calls = 0
    _kc_fit_known = (barmeasure._page, 60)
    def maximumHeight(self): return 60
    def height(self): return 60
    def width(self): return 390
    def adjustHeightToFit(self): Web.calls += 1


w = Web(); barmeasure._measure_once(w)
got = []
for tries in (0, 1, 0):  # the page's word; Kioku's second look after a too tall one; and as before
    w._kioku_stale_tries, Web.calls = tries, 0
    w.adjustHeightToFit(); w.adjustHeightToFit()
    got.append(Web.calls)
ok = sum(a == b for a, b in zip(got, (0, 2, 0)))
print(f"{ok}/3", got)
sys.exit(ok != 3)
