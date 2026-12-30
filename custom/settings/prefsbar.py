"""Kioku's title bar over Preferences, for its pages too.

Kioku gives every full-screen window a bar with ‹ Back and the title as it shows. Here the title follows the page and
Back goes up a level, so there is one bar, not Kioku's with another below it, and no Close and Help row: Back on the
list closes Preferences, which saves, as Close did. Without a bar (Preferences isn't one of Kioku's full-screen windows)
the pages have a header of their own (cards.Header, in prefsnav.py).
"""

from __future__ import annotations

import logging
from typing import Any

from ..core.state import is_night
from ..ui import textsize

logger = logging.getLogger(__name__)

LOOKS = 12  # Kioku adds the bar on Show or just after; a busy start (RWKV loading) can take a while
LOOK_MS = 150


def no_default_buttons(window: Any) -> None:
    """No button of the window is the default one: Qt makes the next one that, with Close hidden Back, and Anki's style
    sheet draws a frame around it."""
    from aqt.qt import QPushButton

    for button in window.findChildren(QPushButton):
        button.setAutoDefault(False)
        button.setDefault(False)


def _plain_button(button: Any, accent: str) -> None:
    """A text button with no frame in any state. Anki's style sheet draws one around :default, :focus and :hover, which
    iOS keeps after a tap; the button's own sheet wins over it."""
    button.setAutoDefault(False)
    button.setDefault(False)
    button.setStyleSheet(
        "QPushButton, QPushButton:hover, QPushButton:focus, QPushButton:pressed, "
        "QPushButton:default, QPushButton:default:hover, QPushButton:flat {"
        f" border: none; outline: none; margin: 0px; background: transparent; color: {accent};"
        " font-size: 17px; padding: 6px 4px; text-align: left; }"
    )


class PrefsBar:
    def __init__(self, nav: Any) -> None:
        self.nav = nav
        self.widget: Any = None  # Kioku's bar, once found
        self.back: Any = None  # its button
        self.back_text = "‹ Back"  # what Kioku has written on that
        self._looked = 0

    def find(self) -> None:
        """After each Show of the window."""
        from aqt.qt import QPushButton, Qt, QTimer, QWidget

        try:
            import kioku.windows as windows

            name = windows.BAR_PROPERTY
        except Exception:
            return
        bar = self.nav.prefs.findChild(QWidget, name, Qt.FindChildOption.FindDirectChildrenOnly)
        if bar is None and self._looked < LOOKS:
            self._looked += 1
            QTimer.singleShot(LOOK_MS, self.find)
        elif bar is not None and bar is not self.widget and (buttons := bar.findChildren(QPushButton)):
            self._take(bar, buttons[0])

    def _take(self, bar: Any, back: Any) -> None:
        from aqt.qt import QLabel, qconnect

        from ..input import backtap
        from ..ui import barbuttons, look, navbar

        nav = self.nav
        self.widget, self.back = bar, back
        self.paint()
        # (with iOS 26 title bars navbar.py has emptied the button, a chevron is its icon, and kept the text on the bar)
        self.back_text = getattr(bar, "_kc_back_text", None) or back.text() or "‹ Back"
        try:
            back.clicked.disconnect()
        except TypeError:
            pass
        qconnect(back.clicked, lambda _=False: self._clicked())
        backtap.attach(bar, back)
        if navbar._active():
            barbuttons.glass_back(back)
        else:
            _plain_button(back, look.palette(is_night())["accent"])
        # Kioku draws a rule under it, a stray line where the bar and the page are one color
        bar.paintEvent = lambda _evt: None
        title = bar.findChild(QLabel)
        if title is not None:
            title.setProperty("kcBarTitle", True)
        for w in (back, title):
            if w is not None:
                w.style().unpolish(w)
                w.style().polish(w)
        nav.header.widget.setVisible(False)
        no_default_buttons(nav.prefs)
        box = getattr(nav.prefs.form, "buttonBox", None)
        if box is not None:
            box.setVisible(False)
        whole = nav.prefs.layout()
        if whole is not None:
            m = whole.contentsMargins()
            whole.setContentsMargins(m.left(), m.top(), m.right(), 0)
        nav.turned(nav.tabs.currentIndex())
        bar.update()

    def _clicked(self) -> None:
        if self.nav.tabs.currentIndex() != 0:
            self.nav.back()
        else:
            self.nav.prefs.close()

    def paint(self) -> None:
        """In the grouped background's color, its title in the text's."""
        from aqt.qt import QColor, QPalette

        from ..ui import look

        if self.widget is None:
            return
        c = look.palette(is_night())
        pal = self.widget.palette()
        pal.setColor(QPalette.ColorRole.Window, QColor(c["bg"]))
        self.widget.setPalette(pal)
        # (the title as in the window's style sheet, which isn't always there, and the app's knows no Light to Dark)
        self.widget.setStyleSheet(
            f"QLabel {{ font-size: 17px; font-weight: 600; color: {c['fg']}; }}"
            f' QPushButton[kcChevronBack="false"] {{ border: none; outline: none; margin: 0px;'
            f" background: transparent; color: {c['accent']}; font-size: 17px; padding: 8px 12px; }}"
        )

    def _title(self, text: str) -> None:
        self.nav.prefs.setWindowTitle(text)
        update = getattr(self.widget, "update_title", None)
        if callable(update):
            update()

    def list_title(self, anew: bool = False) -> None:
        """Over the list the bar has a title only once the large one has scrolled away, as in iOS."""
        nav = self.nav
        if self.widget is None or nav.tabs.currentIndex() != 0:
            return
        large = nav.root_page.large
        if nav.data:
            away = nav.web is not None and nav.web.scrolled
        else:
            away = large is not None and nav.root.verticalScrollBar().value() > large.height() - 4
        title = nav.title if away or large is None else " "
        if anew or nav.prefs.windowTitle() != title:
            self._title(title)

    def show_page(self, index: int, title: str, back_text: str) -> None:
        from ..ui import navbar

        if index == 0:
            self.list_title(anew=True)
        else:
            self._title(title)
        right = getattr(self.widget, "_right", None)  # (as wide as Back, it keeps the title in the middle)
        if navbar._active():  # the chevron alone; the page it goes back to is in its accessibility name
            self.back.setToolTip(back_text if index else "Close")
            width = self.back.width() or 42
        else:
            self._fit_back(index, back_text)
            width = self.back.sizeHint().width()
        if right is not None:
            right.setFixedWidth(width)

    def _fit_back(self, index: int, back_text: str) -> None:
        """A long title gets room by shortening Back, as iOS does."""
        from aqt.qt import QFont, QFontMetrics

        font = QFont(self.back.font())
        font.setPixelSize(textsize.px(17))
        font.setBold(True)
        room = max(self.widget.width(), 320) - 24
        need = QFontMetrics(font).horizontalAdvance(self.nav.prefs.windowTitle()) + 16
        for text in [self.back_text] if index == 0 else ["‹ " + back_text, self.back_text, "‹"]:
            self.back.setText(text)
            if need + 2 * self.back.sizeHint().width() <= room:
                break
