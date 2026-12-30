"""Remaining Time's settings as Kioku's own pages (Preferences › Remaining Time): one page of the kit's rows, and one
for the box's fields, a picture of the box at the top of both.

What is set once (colours, opacity, what the home buttons are, the keyboard shortcuts) has its rows in the add-on's own
Settings on a computer. A page is kept with its Preferences and made again only when a setting has changed behind it. A
value is saved 0.4 s after the last tap; the add-on is told, which works out the box on the card behind the page again,
only once the taps have stopped, as that would be in the way of the next one. Closing does both at once."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from aqt.qt import QTimer, sip

from ..bars import barstyle
from ..config import save, settings
from ..core import guard
from ..settings import undo
from ..settings.controls import put
from . import rtbox
from .rtfields import FIELDS, GROUPS, BoxPreview, Order

TITLE = "Remaining Time"
SAVE_MS = 400  # after the last tap
TELL_MS = 1500  # after that
# key: (name, region, height in %)
PLACES = {
    "bl": ("Bottom Left", "left-column", 95),
    "br": ("Bottom Right", "right-column", 95),
    "tl": ("Top Left", "left-column", 5),
    "tr": ("Top Right", "right-column", 5),
    "l": ("Left Side", "left-column", 50),
    "r": ("Right Side", "right-column", 50),
    "b": ("One Line at the Bottom", "bottom-center", None),
    "t": ("One Line at the Top", "top-center", None),
}
DROPPED = "Where You Dropped It"
OLD_LINES = {"bottom-left": "b", "bottom-right": "b", "top-left": "t", "top-right": "t"}


def place_of(region: str, v: Any) -> str:
    """The choice that stands for where the box is ("free": none of them)."""
    region = str(region or "")
    if region in OLD_LINES:
        return OLD_LINES[region]
    for key, (_name, r, at) in PLACES.items():
        if r == region and (at is None or abs(int(v) - at) <= (5 if at == 50 else 0)):
            return key
    return "free"


def _time(minutes: int) -> str:
    if not minutes:
        return "Off"
    return f"{minutes // 60} h" if minutes >= 60 and minutes % 60 == 0 else f"{minutes} min"


def _look_now() -> tuple[Any, ...]:
    """The kit's own settings of the box, and the bars' look: the page is made again when they change."""
    s = settings()
    return s.get("rt_look"), s.get("rt_tone"), s.get("rt_join"), s.get("rt_button"), barstyle.capsule()


class Pages:
    """The page, its Fields page, and the values (nav: PrefsNav; rt: the add-on's module)."""

    def __init__(self, nav: Any, rt: Any) -> None:
        self.nav, self.rt = nav, rt
        self.conf: dict[str, Any] = {}  # the add-on's settings, as the page shows them
        self.look: Any = None  # _look_now() as the page was made
        self.page: Any = None
        self.fields: Any = None
        self.views: list[Any] = []  # the pictures of the box
        self.unsaved: set[str] = set()
        self.untold: set[str] = set()  # saved, the card not told yet
        self.saver = self._after(self._save)
        self.teller = self._after(self._tell)
        self.shows: list[Callable[[], Any]] = []  # each has a row show what is set now

    def _after(self, act: Callable[[], None]) -> QTimer:
        timer = QTimer(self.nav.prefs)
        timer.setSingleShot(True)
        timer.timeout.connect(act)
        return timer

    # --- the values ---------------------------------------------------------------------------------

    def set(self, values: dict[str, Any], which: str = "", name: str = "") -> None:
        """which: the part of it that was touched (a field), a change of its own for Undo."""
        old = self._now(values)
        undo.add(name, lambda: self._back(old), lambda: self._differ(old), ("rt", which, *old))
        self._set(values)

    def _now(self, keys: Iterable[str]) -> dict[str, Any]:
        return {k: self.conf[k] for k in keys if k in self.conf}

    def _here(self) -> Pages:
        """The page there is now: Settings may have been made anew since."""
        pages = (getattr(nav.remaining_time, "pages", None) for nav in undo.shown())
        return next((p for p in pages if p is not None), self)

    def _differ(self, old: dict[str, Any]) -> bool:
        here = self._here()
        now = {**self.rt.config.get(), **{k: here.conf[k] for k in here.unsaved}}
        return any(now.get(k) != v for k, v in old.items())

    def _back(self, old: dict[str, Any]) -> None:
        """Undo, with or without Settings on the screen."""
        here = self._here()
        if not sip.isdeleted(here.saver):
            here.commit()
        conf = self.rt.config.get()
        conf.update(old)
        self.rt.config.save(conf)
        here.conf.update(old)
        if self.rt.addon is not None:
            self.rt.addon.on_settings_saved(set(old))
        here.refresh()

    def refresh(self) -> None:
        """Every row shows what is set now."""
        self.look = _look_now()
        try:
            for show in self.shows:
                show()
            self._draw_views()
        except RuntimeError:  # its page is gone
            self.look = None

    def _set(self, values: dict[str, Any]) -> None:
        self.conf.update(values)
        self.unsaved |= set(values)
        self.saver.start(SAVE_MS)
        self.teller.stop()
        self._draw_views()

    @guard.safe(None)
    def commit(self) -> None:
        self._save()
        self._tell()

    @guard.safe(None)
    def _save(self) -> None:
        self.saver.stop()
        keys, self.unsaved = self.unsaved, set()
        if not keys:
            return
        now = self.rt.config.get()
        now.update({k: self.conf[k] for k in keys})
        self.rt.config.save(now)
        self.untold |= keys
        self.teller.start(TELL_MS)

    @guard.safe(None)
    def _tell(self) -> None:
        self.teller.stop()
        keys, self.untold = self.untold, set()
        if keys:
            self.rt.addon.on_settings_saved(keys)

    def _own(self, key: str, value: Any) -> None:
        """A setting of the kit's, not the add-on's."""
        with_it = {"column_background": value == "panel"} if key == "rt_look" and value != "bars" else {}
        old = self._now(("column_background",) if key == "rt_look" else ())
        undo.remember({key}, also=lambda: self._back(old) if old else None)
        save({key: value})
        self.look = _look_now()
        if with_it:
            self._set(with_it)
        rtbox.refresh()
        self._draw_views()

    # --- rows ---------------------------------------------------------------------------------------

    def _switch(self, card: Any, key: str, text: str) -> None:
        if key in self.conf:  # (an add-on from before this setting has none: the app was updated first)
            row = card.switch(text, bool(self.conf[key]), lambda v: self.set({key: bool(v)}))
            self.shows.append(lambda: put(row, self.conf[key]))

    def _own_switch(self, card: Any, key: str, text: str) -> None:
        row = card.switch(text, bool(settings().get(key)), lambda v: self._own(key, bool(v)))
        self.shows.append(lambda: put(row, settings().get(key)))

    def _minutes(self, card: Any, key: str, text: str, choices: tuple[int, ...]) -> None:
        now = int(self.conf[key])
        names = {str(m): _time(m) for m in (0, *choices)}
        names.setdefault(str(now), f"{now} min")
        row = card.picker(text, names, str(now), None, lambda v: self.set({key: int(v)}))
        self.shows.append(lambda: put(row, str(self.conf[key])))

    def _place(self, card: Any) -> None:
        now = place_of(self.conf["bar_region"], self.conf["column_vertical"])

        def chosen(key: str) -> None:
            if key == "free":
                return
            _name, region, at = PLACES[key]
            values = {"bar_region": region, **({"column_vertical": at} if at is not None else {})}
            if not self.conf["bar_region_landscape"]:  # (Same as Portrait)
                values["column_vertical_landscape"] = values.get("column_vertical", self.conf["column_vertical"])
            self.set(values)

        row = card.picker("Portrait", self._places(now), now, None, chosen)
        self.shows.append(lambda: put(row, place_of(self.conf["bar_region"], self.conf["column_vertical"])))

    def _place_sideways(self, card: Any) -> None:
        def place() -> str:
            region = self.conf["bar_region_landscape"]
            return place_of(region, self.conf["column_vertical_landscape"]) if region else ""

        now = place()

        def chosen(key: str) -> None:
            if key == "free":
                return
            _name, region, at = PLACES[key] if key else ("", "", self.conf["column_vertical"])
            self.set({"bar_region_landscape": region, **({"column_vertical_landscape": at} if at is not None else {})})

        row = card.picker("Landscape", self._places(now, {"": "Same as Portrait"}), now, None, chosen)
        self.shows.append(lambda: put(row, place()))

    @staticmethod
    def _places(now: str, first: dict[str, str] | None = None) -> dict[str, str]:
        names = {**(first or {}), **{key: name for key, (name, _region, _at) in PLACES.items()}}
        return {"free": DROPPED, **names} if now == "free" else names

    # --- the picture of the box ---------------------------------------------------------------------

    def _picture(self, page: Any) -> None:
        view = BoxPreview(lambda: self.conf)
        view.kc_frame = page.pin_picture(view)  # type: ignore[attr-defined]
        self.views.append(view)
        self._draw_views()

    def _draw_views(self) -> None:
        """It is there while the box is."""
        for view in list(self.views):
            try:
                view.kc_frame.setVisible(bool(self.conf["bar_enabled"]))
                view.update()
            except RuntimeError:  # its page is gone
                self.views.remove(view)

    # --- the page -----------------------------------------------------------------------------------

    def build(self) -> Any:
        self.commit()
        self.conf, self.views, self.shows = dict(self.rt.config.get()), [], []
        self.look = _look_now()
        page = self.nav.page(TITLE)
        self._picture(page)
        card = page.section()
        card.action("Open Dashboard", self._dashboard)
        card.action("Reset Session…", self._new_session)
        card = page.section()
        self._switch(card, "bar_enabled", "Show on Cards")
        self.count = card.nav("Fields", self.open_fields, detail=str(len(self.conf["bar_fields"])))
        self.shows.append(lambda: self.count.kc_detail(str(len(self.conf["bar_fields"]))))
        self._switch(card, "bar_progress", "Progress Line")
        self._own_switch(card, "rt_button", "Settings Button")
        card = page.section("Style")
        look = str(settings().get("rt_look"))
        back = card.picker("Background", rtbox.LOOKS, look, None, lambda v: self._own("rt_look", v))
        tone = card.picker("Color", rtbox.TONES, rtbox.tone(), None, lambda v: self._own("rt_tone", v))
        size = int(self.conf["bar_font_size"])
        size_row = card.stepper("Text Size", size, 9, 28, lambda v: self.set({"bar_font_size": int(v)}))
        self.shows += [
            lambda: put(back, str(settings().get("rt_look"))),
            lambda: put(tone, rtbox.tone()),
            lambda: put(size_row, self.conf["bar_font_size"]),
        ]
        self._switch(card, "clock_24h", "24-Hour Time")
        self._position(page)
        card = page.section("Decks")
        self._switch(card, "home_buttons", "Buttons Under the Deck List")
        self._switch(card, "overview_estimate", "Time to Finish on a Deck's Page")
        card = page.section("Sessions")
        self._minutes(card, "idle_new_session_minutes", "New Session After", (15, 30, 60, 120, 240))
        self._minutes(card, "daily_goal_minutes", "Daily Goal", (30, 45, 60, 90, 120, 180, 240))
        self._minutes(card, "break_reminder_minutes", "Break Reminder", (25, 45, 60, 90))
        self._switch(card, "slow_pace_warning", "Slow-Down Warning")
        if "save_data" in self.conf:
            card = page.section("Data")
            self._switch(card, "save_data", "Save Data")
            page.note(
                "Each answer's prediction and each session, for the dashboard and for Predicted to learn from. "
                "Off, nothing new is kept and the rest stays. Anki's own history isn't affected."
            )
        card = page.section()
        card.action("Reset These Settings…", self._reset, danger=True)
        page.finish()
        return page

    def _position(self, page: Any) -> None:
        card = page.section("Position")
        self._place(card)
        self._place_sideways(card)
        self._switch(card, "bar_snap", "Snap to the Edges")
        self._switch(card, "bar_tuck", "Swipe Off Screen")
        note = "Drag the box on a card to move it. Pinch it to resize it."
        if "bar_tuck" in self.conf:
            note += " Swipe it off the left or right edge to put it away. The arrow there brings it back."
        if barstyle.capsule():
            self._own_switch(card, "rt_join", "Join the Answer Bar")
            note += " At the bottom, it joins the answer bar or stays a block of its own."
        page.note(note)

    def _dashboard(self) -> None:
        self.commit()
        self.rt.addon.dashboard.show()

    def _sure(self, question: str) -> bool:
        from aqt.utils import askUser

        return askUser(question, parent=self.nav.prefs, defaultno=True, title=TITLE)

    def _new_session(self) -> None:
        from aqt.utils import tooltip

        if self._sure("Reset the session? Time, cards and pace count from zero."):
            self.rt.addon.tracker.reset()
            tooltip("The session was reset.", parent=self.nav.prefs)

    def _reset(self) -> None:
        if self._sure("Reset Remaining Time's settings to their defaults?"):
            self.set(dict(self.rt.config.DEFAULTS))
            self.commit()
            self.look = None  # (the page is made again when next opened)
            self.nav.back()

    # --- the Fields page ----------------------------------------------------------------------------

    def open_fields(self) -> None:
        page = self.nav.page("Fields")
        self._picture(page)
        ticks: dict[str, Callable[[bool], None]] = {}

        def tapped(key: str) -> None:
            now = list(self.conf["bar_fields"])
            now.remove(key) if key in now else now.append(key)
            self._chose(now, key)
            self.order.set_keys(now)
            ticks[key](key in now)

        for title, keys in GROUPS:
            card = page.section(title)
            for key in keys:
                row = card.check(FIELDS[key][0], key in self.conf["bar_fields"], lambda k=key: tapped(k))
                ticks[key] = row.kc_tick
        self.order = Order(self.conf["bar_fields"], self._chose)
        page.section("Order")._add(self.order)
        order = self.order

        def show() -> None:
            now = list(self.conf["bar_fields"])
            for key, tick in ticks.items():
                tick(key in now)
            order.set_keys(now)

        self.shows.append(show)
        page.note("Drag the lines to change the order.")
        page.finish()
        old, self.fields = self.fields, page
        self.nav.open(page.outer, "Fields")
        self._drop(old)

    def _chose(self, keys: list[str], tapped: str = "") -> None:
        self.set({"bar_fields": list(keys)}, tapped, "" if tapped else "Order of the Fields")
        self.count.kc_detail(str(len(keys)))

    # --- opening ------------------------------------------------------------------------------------

    def fresh(self) -> Any:
        """The page with the settings as they are now: made again only if they changed since (the box dragged on a
        card, a sync of the add-on's settings)."""
        self.commit()
        if self.page is not None and self.conf == self.rt.config.get() and self.look == _look_now():
            if not self.nav.data:
                self.page.scroll.verticalScrollBar().setValue(0)
            return self.page.outer
        old, self.page = self.page, self.build()
        self._drop(old)
        return self.page.outer

    def _drop(self, page: Any) -> None:
        """A page made again: the one from before goes out of the dialog."""
        if page is None:
            return
        tabs = self.nav.tabs
        index = tabs.indexOf(page.outer)
        if index >= 0 and index != tabs.currentIndex():
            tabs.removeTab(index)
        page.outer.deleteLater()
