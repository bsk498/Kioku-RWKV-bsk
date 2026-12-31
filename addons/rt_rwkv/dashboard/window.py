"""The dashboard's window, and what its page asks for (its messages begin with "rt:").

Only the open tab is built; each other one is built the first time it is opened. The tabs that read months of the
review log, or every logged prediction, are built on another thread.

Settings is not HTML: it is the native panel of the settings package. While it is open the page shrinks to its row of
tabs and the panel fills the rest of the window.

The page says how wide it is as it loads and as the window or the phone turns, and the open tab is drawn again when
its charts have another width by that.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable

from .. import config
from ..device import TOUCH
from ..files import WEB
from ..formats import esc
from ..tasks import in_background, log
from . import accuracy_tab, cards_part, charts, days_tab, hours_tab, page, resets, rwkv_tab, session_tab, speed_tab
from .page import Tab
from .parts import empty

GEOMETRY = "rt_rwkv_dashboard"
NO_LIMIT = 16777215  # Qt's QWIDGETSIZE_MAX
OF_THE_SESSION = {"rwkv", "accuracy"}  # the tabs that show the session among other things
SHOWS = {"clock_24h", "daily_goal_minutes", "save_data"}  # the settings its page shows
MARGINS = 64  # px: the page's and a card's, at both sides (web/dashboard.css)
TWO_IN_A_ROW = 900  # px, a window wider than this (the same)

TABS = [
    Tab("session", "Session", session_tab.html, lambda d: (d.tracker.session, d.est, d.today)),
    Tab(
        "days",
        "Days",
        days_tab.html,
        lambda d: (d.mw.col, d.ranges["days"], config.get()["daily_goal_minutes"]),
        background=True,
    ),
    Tab(
        "hours",
        "Time of day",
        hours_tab.html,
        lambda d: (d.mw.col, d.ranges["hours"], config.get()["clock_24h"]),
        background=True,
        short="Hours",
    ),
    Tab("speed", "Speed", speed_tab.html, lambda d: (d.mw.col, d.ranges["speed"], d.speed), background=True),
    Tab("accuracy", "Accuracy", accuracy_tab.html, lambda d: (d,)),
    Tab(
        "rwkv",
        "Predictions",
        rwkv_tab.html,
        rwkv_tab.given,
        background=True,
        reads_collection=False,
        short="RWKV",
    ),
    Tab("settings", "Settings", lambda: "", lambda d: ()),
]
TAB = {tab.key: tab for tab in TABS}


def failure(e: BaseException) -> str:
    return empty(f"Could not build this tab: {esc(e)}")


class Dashboard:
    def __init__(self, mw, tracker, estimator, on_settings_saved: Callable):
        self.mw = mw
        self.tracker = tracker
        self.est = estimator
        self.on_settings_saved = on_settings_saved
        # another settings screen (Kioku's Preferences): the Settings tab then opens that, so they have one look
        self.open_settings: Callable[[], None] = lambda: None
        self.settings_elsewhere: Callable[[], bool] = lambda: False

        self.dialog = None
        self.web = None
        self.panel = None
        self.tab = "session"
        self.ranges = {"days": 30, "hours": 90, "speed": 30}
        self.speed = speed_tab.View()
        self.today: tuple[float, int] | None = None  # session_tab.read_today
        self._nav_height = 52
        self._built: set[str] = set()  # tabs whose content is on the page, or on its way there
        self._latest: dict[str, int] = {}  # tab -> the number of its last build, so a slower earlier one can't win
        self._messages: dict[str, Callable] = {
            "size": self._measured,
            "tab": self._tab_opened,
            "range": self._range_picked,
            "decksby": self._decks_sorted,
            "morecards": lambda: cards_part.show_all(self),
            "browse": self._browse,
            "opensettings": lambda: self.open_settings(),
            "retrain": self._retrain,
            "reset": lambda: self.tracker.reset(),
            "resetgraph": lambda chart: self._chart_reset(chart, resets.reset),
            "unreset": lambda chart: self._chart_reset(chart, resets.show_all),
        }

    # ---- the window --------------------------------------------------------------
    def show(self, tab: str | None = None) -> None:
        if tab:
            self.tab = tab
        if self.dialog is None:
            self._open()
        else:
            self.render()
            if self.tab == "settings" and self.panel is not None:
                self.panel.load()
            self.dialog.raise_()
            self.dialog.activateWindow()
        self.dialog.show()

    def _open(self) -> None:
        from aqt.qt import QDialog, QIcon, Qt, QVBoxLayout
        from aqt.utils import disable_help_button, restoreGeom
        from aqt.webview import AnkiWebView

        d = QDialog(None)
        self._colour_window(d)
        d.setWindowTitle("Remaining Time")
        d.setWindowIcon(QIcon(os.path.join(WEB, "icon.svg")))
        disable_help_button(d)
        d.setMinimumSize(360, 400)
        d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        layout = QVBoxLayout(d)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        web = AnkiWebView(parent=d, title="rt_rwkv dashboard")
        web.set_bridge_command(self._on_bridge, self)
        layout.addWidget(web, 1)
        restoreGeom(d, GEOMETRY, default_size=(1000, 740))
        d.finished.connect(self._on_close)
        self.dialog, self.web, self.panel, self.today = d, web, None, None
        self._guess_width()
        self.render()

    def _on_close(self, *_) -> None:
        from aqt.utils import saveGeom

        dialog, web = self.dialog, self.web
        self.dialog = self.web = self.panel = None
        self.speed = speed_tab.View(self.speed.by)
        # each by itself: with no profile open the size can't be kept, and the view has to let go all the same
        for close in (lambda: saveGeom(dialog, GEOMETRY), lambda: web.cleanup()):
            try:
                close()
            except Exception as e:
                log("closing the dashboard:", e)

    @staticmethod
    def _colour_window(dialog) -> None:
        """On a phone the window's own background is the page's and the Settings tab's."""
        if not TOUCH:
            return
        from aqt.qt import QColor, QPalette
        from aqt.theme import theme_manager

        palette = dialog.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor("#000000" if theme_manager.night_mode else "#f2f2f7"))
        dialog.setPalette(palette)
        dialog.setAutoFillBackground(True)

    def on_theme_change(self) -> None:
        """The page and the Settings tab follow by themselves, the window's background is set here."""
        if self.dialog is not None:
            try:
                self._colour_window(self.dialog)
            except Exception as e:
                log("the dashboard's colour:", e)

    def _lay_out(self) -> None:
        """The page, or the row of tabs and the settings panel."""
        if self.web is None:
            return
        settings = self.tab == "settings"
        self._to_the_edge(not settings)
        if not settings:
            if self.panel is not None:
                self.panel.hide()
            self.web.setMinimumHeight(0)
            self.web.setMaximumHeight(NO_LIMIT)
        elif self.panel is not None or self.dialog is not None:
            if self.panel is None:
                self.panel = self._settings_panel()
            self.web.setFixedHeight(int(self._nav_height * self._zoom()) + 1)
            self.panel.show()

    def _zoom(self) -> float:
        try:
            return self.web.zoomFactor()
        except Exception:
            return 1.0

    def _settings_panel(self):
        from ..settings import SettingsPanel

        panel = SettingsPanel(self.on_settings_saved, self.dialog)
        panel.hide()
        self.dialog.layout().addWidget(panel, 1)
        return panel

    def _to_the_edge(self, to: bool) -> None:
        """On a phone the page goes down to the screen's edge (Kioku tells it how much of that the home indicator
        takes: --kioku-safe-bottom). Not the settings panel, whose widgets know nothing of that."""
        if TOUCH and self.dialog is not None and bool(self.dialog.property("kioku_edge_to_edge")) != to:
            self.dialog.setProperty("kioku_edge_to_edge", to)

    # ---- the page ----------------------------------------------------------------
    def render(self) -> None:
        self._built = set()
        tab = TAB[self.tab]
        inside = {} if tab.background else {self.tab: self._build(tab)}
        body, head = page.document(TABS, self.tab, inside, self._settings_elsewhere())
        self.web.stdHtml(body, head=head, context=self)
        if tab.background:
            self._fill(self.tab)
        else:
            self._on_page(self.tab)
        self._lay_out()

    def _settings_elsewhere(self) -> bool:
        try:
            return bool(self.settings_elsewhere())
        except Exception:
            return False

    def _build(self, tab: Tab, **also) -> str:
        try:
            return tab.html(*tab.given(self), **also)
        except Exception as e:
            return failure(e)

    def _fill(self, key: str, **also) -> None:
        """Puts the tab's content on the page: at once, or when it is built. also: what its html takes besides."""
        tab = TAB[key]
        build = self._latest[key] = self._latest.get(key, 0) + 1
        if not tab.background:
            self.replace(f"tab-{key}", self._build(tab, **also))
            self._on_page(key)
            return
        self._built.add(key)
        web = self.web
        # Read here, on the main thread. The settings above all: config.get() on another thread could fill its cache
        # again from the settings as they were just before a save, and keep them until the next one.
        try:
            given = tab.given(self)
        except Exception as e:
            self.replace(f"tab-{key}", failure(e))
            return

        def done(future) -> None:
            if self.web is not web or self._latest[key] != build:
                return  # the window was closed, or a newer build was asked for
            e = future.exception()
            self.replace(f"tab-{key}", failure(e) if e else future.result())

        in_background(self.mw, lambda: tab.html(*given), done, uses_collection=tab.reads_collection)

    def _on_page(self, key: str) -> None:
        self._built.add(key)
        if key == "session":
            session_tab.read_today(self)

    def replace(self, el_id: str, html: str) -> None:
        """What is inside an element of the page."""
        if self.web is not None:
            self.web.eval(f"rtSet({json.dumps(el_id)}, {json.dumps(html)})")

    def rebuild(self, key: str) -> None:
        """Once something it shows is done in the background. Not after the window closed: a build can start a replay
        of the whole review log."""
        if self.web is not None:
            self._fill(key)

    # ---- what the page asks for --------------------------------------------------
    def _on_bridge(self, message: str) -> None:
        kind, _, rest = message.partition(":")
        if kind != "rt":
            return
        action, *args = rest.split(":")
        handler = self._messages.get(action)
        if handler is not None:
            handler(*args)

    def _measured(self, tabs: str, inside: str, beside: str) -> None:
        """How tall the row of tabs is, how wide a card is inside, and whether two stand in a row ("1")."""
        try:
            self._nav_height = max(30, min(200, int(float(tabs))))
            redraw = charts.fit(float(inside), beside == "1")
        except ValueError:
            return
        self._lay_out()
        if redraw:
            self._built.clear()
            if self.tab != "settings":
                self._fill(self.tab)

    def _guess_width(self) -> None:
        """Before the page can say it, so that its first charts needn't be drawn twice. On a phone every window is as
        wide as the screen."""
        try:
            width = (self.dialog.screen().size() if TOUCH else self.dialog.size()).width() / self._zoom()
            charts.fit(width - MARGINS, width > TWO_IN_A_ROW)
        except Exception as e:
            log("the dashboard's width:", e)

    def _tab_opened(self, key: str) -> None:
        self.tab = key
        if key == "settings" and self.panel is not None:
            self.panel.load()
        self._lay_out()
        if key == "session" or key not in self._built:  # (the session goes on while the window is open)
            self._fill(key)

    def _range_picked(self, tab: str, days: str) -> None:
        self.ranges[tab] = int(days)
        self._fill(tab)

    def _decks_sorted(self, by: str) -> None:
        """On the page they are already."""
        self.speed.by = by

    def _browse(self, card: str) -> None:
        """Over this window, which is there again once Browse is closed."""
        import aqt

        if self.mw.col is not None:
            aqt.dialogs.open("Browser", self.mw, search=(f"cid:{int(card)}",))

    def _retrain(self) -> None:
        self.est.trainer.retrain(force=True, on_done=lambda _model: self.rebuild("accuracy"))
        self._fill("accuracy", training=True)

    def session_changed(self) -> None:
        """A new one was begun, here or elsewhere."""
        self._built -= OF_THE_SESSION
        for key in {"session", self.tab} & {"session", *OF_THE_SESSION}:
            self.rebuild(key)

    def answered(self) -> None:
        """The next card is up beside the window, which stays open on a computer: the session has an answer more, or
        after an undo one less."""
        self._built -= OF_THE_SESSION
        if self.tab == "session":
            self.rebuild("session")

    def settings_changed(self, changed: set[str] | None) -> None:
        """Saved in the settings over it (None: any of them)."""
        if self.web is not None and (changed is None or SHOWS & set(changed)):
            self._built.clear()
            if self.tab != "settings":
                self._fill(self.tab)

    def _chart_reset(self, chart: str, how: Callable[[str], None]) -> None:
        if chart not in resets.TAB_OF:
            return
        how(chart)
        if chart == "calibration":  # (the session's own load times aren't dated)
            s = self.tracker.session
            s.timed_from = (len(s.stages), len(s.refreshes)) if how is resets.reset else (0, 0)
            self.tracker.save(background=True)
        self._fill(resets.TAB_OF[chart])
