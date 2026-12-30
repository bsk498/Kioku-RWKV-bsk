"""touch 4: only the page of the window in front keeps scrollsToTop, set
again only when something changed."""
import sys, types

import paths

paths.fakes()
import aqt
from aqt.qt import QApplication, QTimer
from kioku import custom, webengine
from kioku.custom.input import statustap, touch
from kioku_platform import webview as wk

statustap.sys = types.SimpleNamespace(platform="ios")
calls = []


class Scroll:
    def __init__(self, owner):
        self.owner, self.tops = owner, True  # WebKit's default

    def setScrollsToTop_(self, on):
        self.tops = bool(on)
        calls.append((self.owner, bool(on)))


class Native:
    n = 100

    def __init__(self, name):
        Native.n += 1
        self.name, self.ptr = name, types.SimpleNamespace(value=Native.n)
        self.scrollView = Scroll(name)


class View(webengine.QWebEngineView):
    def __init__(self, name, w=390, h=600, visible=True):
        self.native = Native(name)
        self.w, self.h, self.visible = w, h, visible
        wk._views[self.native.ptr.value] = types.SimpleNamespace(webview=self.native)

    def page(self):
        return types.SimpleNamespace(_web=types.SimpleNamespace(webview=self.native))

    def width(self): return self.w
    def height(self): return self.h
    def isVisible(self): return self.visible


class Window:
    def __init__(self, views): self.views = views
    def findChildren(self, cls): return list(self.views) + [object()]  # other widgets too


top, main, bottom, panel = View("top", h=32), View("main"), View("bottom", h=90), View("addon panel", 200, 120)
mw = types.SimpleNamespace(pm=types.SimpleNamespace(meta={custom.config.KEY: {}}), toolbarWeb=top, web=main, bottomWeb=bottom)
aqt.mw = mw


def state():
    return {v.webview.name: v.webview.scrollView.tops for v in wk._views.values()}


# main window in front
webengine._window_order.window = mw
statustap.update()
assert state() == {"top": False, "main": True, "bottom": False, "addon panel": False}, state()
assert len(calls) == 4
print("main window:", state())

# nothing changed: nothing is sent again
calls.clear()
statustap.update()
statustap.update()
assert calls == []
print("unchanged: 0 calls")

# Browse opens with a small sidebar page and a large preview
side, preview, hidden = View("sidebar page", 120, 300), View("preview", 390, 500), View("hidden", 390, 700, visible=False)
browse = Window([side, preview, hidden])
webengine._window_order.window = browse
calls.clear()
statustap.update()
s = state()
assert [k for k, v in s.items() if v] == ["preview"], s
print("another window in front:", [k for k, v in s.items() if v])

# it closes: back to the card
del wk._views[side.native.ptr.value], wk._views[preview.native.ptr.value], wk._views[hidden.native.ptr.value]
webengine._window_order.window = mw
statustap.update()
assert [k for k, v in state().items() if v] == ["main"]

# a window with no page: none asks (nothing to scroll)
webengine._window_order.window = Window([])
statustap.update()
assert not any(state().values())
webengine._window_order.window = mw
statustap.update()

# switched off: every view as WebKit makes it
mw.pm.meta[custom.config.KEY] = {"scroll_to_top": False}
statustap.update()
assert all(state().values()), state()
mw.pm.meta[custom.config.KEY] = {}
statustap.update()
assert [k for k, v in state().items() if v] == ["main"]
print("off: all as WebKit's default; on again:", [k for k, v in state().items() if v])

# several window changes in a row: one pass
QTimer.pending.clear()
for _ in range(5):
    statustap.later()
assert len(QTimer.pending) == 1
QTimer.run()
statustap.later()
assert len(QTimer.pending) == 1
QTimer.run()
print("five changes together: one pass")

# not on iOS: nothing
statustap.sys = types.SimpleNamespace(platform="linux")
calls.clear()
statustap._told = None
statustap.update()
statustap.later()
assert calls == [] and not QTimer.pending
print("OK")
