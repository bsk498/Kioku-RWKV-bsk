"""The kit's pages in Settings, and what holds them together while Settings is open.

Each page is built the first time it is opened or searched. In the one list (onelist.py) they stand among Anki's by
subject; without it they are under Phone, the page of this name. With `ankimobile` off Settings has Kioku's tabs, and
one of them, Phone, has all the rows below each other.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aqt.qt import QTimer

from .. import VERSION
from ..config import DEFAULTS, on, reset
from ..core import compat, guard
from . import onelist, tabpages, undo
from .apply import BOTTOM_SPACE, LIVE_BOTTOM
from .controls import Rows
from .pages import bars, fingers, general, looks, notes

Build = Callable[[Any, "PhoneTab"], None]


def _rwkv_page(page: Any, phone: PhoneTab) -> None:
    from ..rwkv import rwkvlive

    rwkvlive.build(page, phone)


def _calibration_page(page: Any, phone: PhoneTab) -> None:
    from ..rwkv import rwkvcalib

    rwkvcalib.build(page, phone)


def _usage_page(page: Any, phone: PhoneTab) -> None:
    from ..usage import usagepage

    usagepage.build(page, phone)


SECTIONS: dict[str, Build] = {
    "Appearance": looks.appearance,
    "Decks": looks.decks,
    "Cards": looks.cards,
    "Top Bar": bars.top_bar,
    "Answer Bar": bars.answer_bar,
    "Gestures": fingers.gestures,
    "Live Usage": _usage_page,
    "Start and Sync": general.start,
    "General": general.general,
}
GROUP_STARTS = ("Appearance", "Top Bar", "Live Usage")  # under Phone, a card begins at each of these
# opened from a row of another page: title -> (that page, how it is built)
SUBPAGES: dict[str, tuple[str, Build]] = {
    "Text Size": ("Appearance", looks.text_sizes),
    "Heat Map": ("Decks", looks.heat_map),
    "Sizes": ("Answer Bar", bars.sizes),
    "Layout": ("Answer Bar", bars.layout),
    "Button Colors": ("Answer Bar", bars.button_colors),
    "Taps on the Card": ("Gestures", fingers.taps),
    "Redesigned Parts": ("General", general.parts),
    "RWKV": ("", _rwkv_page),  # (a row of the list itself: rwkvprefs.add_rows)
    "Calibration": ("RWKV", _calibration_page),
}
# (not settings: the search doesn't look here)
NOTES: dict[str, Build] = {"Change Notes": notes.newest, "Older Changes": notes.older}

BUILDS = {**SECTIONS, **{title: build for title, (_parent, build) in SUBPAGES.items()}, **NOTES}


class PhoneTab(Rows):
    def __init__(self, prefs: Any, nav: Any) -> None:
        super().__init__(nav)
        self.prefs = prefs
        self.previews: list[tuple[Any, Any]] = []  # (a picture of the settings, its card)
        self._pages: dict[str, Any] = {}
        # with All Changes off its switch is at the top, not far down among rows that do nothing
        self.redesign_first = nav is None and not on("enabled")
        page = self.page(tabpages.PHONE)
        self._status(page)
        if self.redesign_first:
            general.redesign(page, self)
        if nav is not None:
            self._list(page)
        else:
            for build in SECTIONS.values():
                build(page, self)
        page.finish()
        self.scroll = page.scroll
        finished = getattr(prefs, "finished", None)
        if finished is not None:
            finished.connect(lambda _code=0: self._closed())
        self.enable_all(on("enabled"))

    # --- the pages -----------------------------------------------------------------------------------------

    def _status(self, page: Any) -> None:
        build = general.build_line()
        if compat.problems:
            general.problems(page, build + "\n")
        else:
            page.note(f"{build}. All patch points found.")

    def _list(self, page: Any) -> None:
        from ..ui import icons

        card = page.section()
        self.notes_row(card, icon="whatsnew")
        for title in SECTIONS:
            if title in GROUP_STARTS:
                card = page.section()
            card.nav(title, lambda t=title: self.go(t), icon=icons.PHONE.get(title))

    def notes_row(self, card: Any, icon: str | None = None) -> None:
        card.nav("Change Notes", lambda: self.go("Change Notes"), detail=f"-{VERSION.rsplit('-', 1)[-1]}", icon=icon)

    def page_for(self, title: str, build: Callable[[Any], None] | None = None) -> Any:
        """The page, built the first time it is wanted. build: of a page that isn't one of the kit's."""
        page = self._pages.get(title)
        if page is not None:
            return page
        page = self.page(title)
        if build is not None:
            build(page)
        else:
            BUILDS[title](page, self)
        if self.nav is not None:
            onelist.join(self.nav, page, title)
        page.finish()
        self._pages[title] = page
        top = self._top(page)
        top.setProperty("kcPhonePage", True)
        # Preferences' own until it is opened as one of its tabs, or it would miss a change of theme and outlive the
        # window. Hidden: built while the window was, it would show over it with it.
        top.setParent(self.prefs)
        top.hide()
        if not on("enabled"):  # (new rows are)
            self.enable_all(False)
        return page

    @staticmethod
    def _top(page: Any) -> Any:
        return getattr(page, "outer", None) or page.scroll

    def go(self, title: str, build: Callable[[Any], None] | None = None) -> None:
        """Open a page."""
        self.nav.open(self._top(self.page_for(title, build)), onelist.title(title))

    def _cores(self, page: Any) -> None:
        general.cores(page, self)

    # --- pictures of the settings, over a page or in it ----------------------------------------------------

    def pin(self, page: Any, preview: Any) -> None:
        """A picture that stays above the rows as they scroll."""
        from ..ui import cards

        if self.nav is not None:
            frame = page.pin_picture(preview)
        else:
            card = cards.Card()
            card.picture(preview)
            frame = card.frame
            page.widget(frame)
        self.previews.append((preview, frame))
        self.sync_previews()

    def sync_previews(self) -> None:
        """A picture of a part shows while that part is on, and is drawn as the settings are now."""
        from ..review.arranger import Arranger
        from .lookpreview import LookPreview

        for preview, frame in list(self.previews):
            try:
                if not isinstance(preview, Arranger):  # (its card has the rows too)
                    frame.setVisible(on("enabled" if isinstance(preview, LookPreview) else "bottombar"))
                preview.refresh()
            except RuntimeError:  # its page is gone
                self.previews.remove((preview, frame))

    # --- changes -------------------------------------------------------------------------------------------

    def show(self, keys: set[str]) -> None:
        if any(key.startswith("usage_bar") for key in keys):  # each figure's row offers what the other two don't show
            from ..usage import usagepage

            usagepage.offer(self.widgets)
        super().show(keys)
        self.sync_previews()

    def reset_all(self) -> None:
        from aqt.utils import askUser

        if askUser("Reset every Phone setting to its default?", parent=self.scroll.window()):
            undo.remember(DEFAULTS, "Reset")
            reset()
            self.show(set(DEFAULTS))

    def reset_answer_bar(self) -> None:
        from aqt.utils import askUser

        if askUser("Reset the answer bar's layout, sizes and colors?", parent=self.scroll.window()):
            self.changed_all({k: DEFAULTS[k] for k in (LIVE_BOTTOM - {"bottombar"}) | BOTTOM_SPACE})

    def _closed(self) -> None:
        """Settings closed: if the answer bar changed, it is made again (whatever a live update missed)."""
        from ..review import bottombar

        if self.bar_dirty:
            self.bar_dirty = False
            QTimer.singleShot(0, guard.safe(None)(bottombar.rebuild_bar))
