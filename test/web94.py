"""Settings as the web page draws it (webprefs, -94), on a computer: ui39's Preferences with the page in Chromium.

    import web94
    b = web94.Bench(night=False)
    b.open(); b.tap("Phone"); b.shot("/tmp/phone.png")

FakeWeb stands in for Anki's web view: what the kit evals runs in the browser's page, and what the page tells
(pycmd) comes back at each pump().
"""
from __future__ import annotations

import glob
import json
import os

import ui39
from aqt.qt import QWidget
from playwright.sync_api import sync_playwright

from kioku.custom.settings import webprefs

app = ui39.app
_play: list = []


def browser():
    if not _play:
        p = sync_playwright().start()
        try:
            b = p.chromium.launch()
        except Exception:
            found = sorted(glob.glob("/opt/pw-browsers/chromium*/chrome-linux64/chrome")) or ["/opt/pw-browsers/chromium"]
            b = p.chromium.launch(executable_path=found[-1])
        _play[:] = [p, b]
    return _play[1]


class _Page:
    def setBackgroundColor(self, color) -> None:  # noqa: N802
        pass


class FakeWeb(QWidget):
    made: list = []
    motion = "no-preference"  # "reduce": pages change without the slide

    def __init__(self, parent=None, title="", **_k) -> None:
        super().__init__(parent)
        self.context = browser().new_context(viewport={"width": ui39.W, "height": 860}, has_touch=True, is_mobile=True,
                                             device_scale_factor=2, reduced_motion=FakeWeb.motion)
        self.view = self.context.new_page()
        self.errors: list[str] = []
        self.view.on("pageerror", lambda e: self.errors.append(str(e)))
        self.handler = None
        self.sent: list[int] = []
        FakeWeb.made.append(self)

    def set_bridge_command(self, fn, _context) -> None:
        self.handler = fn

    def setZoomFactor(self, _f) -> None:  # noqa: N802
        pass

    def page(self):
        return _Page()

    def setHtml(self, html: str) -> None:  # noqa: N802
        self.view.set_content(html.replace("<script>", "<script>window.__out = []; window.pycmd = function (x) { window.__out.push(x); };", 1))

    def eval(self, js: str) -> None:
        self.sent.append(len(js))
        self.view.evaluate("(js) => { (0, eval)(js); }", js)

    def pump(self) -> None:
        for m in self.view.evaluate("() => window.__out.splice(0)"):
            self.handler(m)


class Bench:
    def __init__(self, night: bool = False, settings: dict | None = None, web: bool = True) -> None:
        import aqt.webview

        self.env = ui39.Env(night=night, settings={"one_list": True, **(settings or {})})
        aqt.webview.AnkiWebView = FakeWeb
        webprefs._s.update(test=web, failed="", host=None)
        self.prefs = None
        if web:
            webprefs.make()
            self.pump()

    @property
    def host(self):
        return webprefs._s["host"]

    @property
    def view(self):
        return self.host.web.view

    def pump(self, rounds: int = 4) -> None:
        for _ in range(rounds):
            for _i in range(4):
                app.processEvents()
            if self.host is not None and self.host.alive():
                self.host.web.pump()

    def open(self):
        self.prefs = self.env.preferences()
        self.size()
        self.pump()
        return self.prefs

    def size(self) -> None:
        w = self.host.web
        if w.width() > 0 and w.height() > 200:
            self.view.set_viewport_size({"width": w.width(), "height": w.height()})

    def settle(self, ms: int = 450) -> None:
        self.pump()
        if FakeWeb.motion != "reduce":
            self.view.wait_for_timeout(ms)
        self.pump()

    # the page on the screen

    def top(self):
        return self.view.locator(".pg:not(.off)").last

    def row(self, name: str):
        return self.top().locator(".row", has=self.view.get_by_text(name, exact=True)).first

    def tap(self, name: str) -> None:
        self.row(name).tap()
        self.settle()

    def back(self) -> None:
        self.prefs.kioku_nav.back()
        self.settle()

    def rows(self) -> list[str]:
        return [t.strip() for t in self.top().locator(".row .t").all_inner_texts()]

    def shot(self, path: str) -> None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.view.screenshot(path=path)


def model(page: dict) -> str:
    return json.dumps(page, indent=1)


def stop() -> None:
    if _play:
        _play[1].close()
        _play[0].stop()
        _play.clear()
