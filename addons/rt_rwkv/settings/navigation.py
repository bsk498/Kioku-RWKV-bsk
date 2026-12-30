"""How to get from page to page: a list beside the page in a wide window; in a narrow one a list that opens each page,
and above a page its name and a button back. Both lists end in Undo Changes and Reset All Settings."""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

from aqt.qt import (
    QAbstractButton,
    QButtonGroup,
    QColor,
    QFont,
    QFontMetrics,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPainter,
    QPainterPath,
    QPen,
    QRectF,
    QScrollArea,
    QSizePolicy,
    Qt,
    QVBoxLayout,
    QWidget,
    pyqtSignal,
)

from ..device import TOUCH
from .controls import Badge, Icon, KeyFocus, LinkButton, capsule, font, painter
from .glyphs import paint_badge, paint_glyph
from .page import Page, scroll_plainly
from .palette import Palette
from .rows import Row, restyled
from .sizes import BADGE, NAV_H, SIDEBAR_W, TEXT

UNDO = "Undo Changes"
RESET = "Reset All Settings…"
NAV_BADGE = 26 if TOUCH else 22
NAV_TEXT = 8 + NAV_BADGE + 10  # where the names start


class Entry(NamedTuple):
    """A page in the lists."""

    name: str
    glyph: str
    colour: str


class NavItem(KeyFocus, QAbstractButton):
    def __init__(self, pal: Palette, entry: Entry):
        super().__init__()
        self.pal = pal
        self.setText(entry.name)
        self.glyph = entry.glyph
        self.color = QColor(entry.colour)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setFixedHeight(NAV_H)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def _behind(self) -> QColor | None:
        if self.isChecked():
            return self.pal.sel
        if self.isDown() or (self.underMouse() and not TOUCH):
            return self.pal.hover
        return None

    def paintEvent(self, e) -> None:
        p = painter(self)
        whole = QRectF(self.rect()).adjusted(0, 1, 0, -1)
        behind = self._behind()
        if behind is not None:
            p.fillPath(capsule(whole, min(10.0, whole.height() / 2)), behind)
        paint_badge(p, QRectF(8, (self.height() - NAV_BADGE) / 2, NAV_BADGE, NAV_BADGE), self.glyph, self.color)
        f = font(self, TEXT, QFont.Weight.DemiBold if self.isChecked() else QFont.Weight.Normal)
        p.setFont(f)
        p.setPen(self.pal.fg)
        room = self.width() - NAV_TEXT - 6
        name = QFontMetrics(f).elidedText(self.text(), Qt.TextElideMode.ElideRight, room)
        left = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
        p.drawText(QRectF(NAV_TEXT, 0, room, self.height()), left, name)
        self.paint_ring(p, capsule(whole.adjusted(1, 1, -1, -1), 9))


class Sidebar(QWidget):
    """Beside the page in a wide window. It scrolls when the window is short, as a phone's on its side is."""

    picked = pyqtSignal(int)
    undo = pyqtSignal()
    reset = pyqtSignal()

    def __init__(self, pal: Palette, entries: Sequence[Entry]):
        super().__init__()
        self.pal = pal
        whole = QVBoxLayout(self)
        whole.setContentsMargins(0, 0, 1, 0)  # the hairline at the right stays uncovered
        body, scroll = QWidget(), QScrollArea()
        scroll_plainly(scroll, body)
        whole.addWidget(scroll)
        self.list = QVBoxLayout(body)
        self.list.setContentsMargins(10, 14, 10, 12)
        self.list.setSpacing(2)

        self.items = QButtonGroup(self)
        for i, entry in enumerate(entries):
            item = NavItem(pal, entry)
            self.items.addButton(item, i)
            self.list.addWidget(item)
        self.items.idClicked.connect(self.picked)
        self.list.addStretch(1)
        self.undo_link = self._link(UNDO, pal.accent, self.undo)
        self.undo_link.setToolTip("Go back to the settings as they were when you opened this tab")
        self._link(RESET, pal.danger, self.reset)
        note = QLabel("Changes are saved as you make them.")
        note.setObjectName("rtNote")
        note.setWordWrap(True)
        note.setContentsMargins(10, 6, 4, 0)
        self.list.addWidget(note)

        bold = QFontMetrics(font(self, TEXT, QFont.Weight.DemiBold))
        longest = max(bold.horizontalAdvance(entry.name) for entry in entries)
        around = NAV_TEXT + 6 + 21 + 1  # (1: a width is a whole number, rounded down)
        self.setFixedWidth(max(SIDEBAR_W, min(SIDEBAR_W + 60, longest + around)))

    def _link(self, text: str, color: QColor, does) -> LinkButton:
        link = LinkButton(self.pal, text, color)
        line = QHBoxLayout()
        line.setContentsMargins(8, 0, 0, 0)
        line.addWidget(link)
        line.addStretch(1)
        self.list.addLayout(line)
        link.clicked.connect(lambda _=False: does.emit())
        return link

    def choose(self, index: int) -> None:
        self.items.button(index).setChecked(True)

    def can_undo(self, can: bool) -> None:
        self.undo_link.setEnabled(can)

    def paintEvent(self, e) -> None:
        QPainter(self).fillRect(QRectF(self.width() - 1, 0, 1, self.height()), self.pal.line)


class PageList(Page):
    """What a narrow window starts from."""

    picked = pyqtSignal(int)
    undo = pyqtSignal()
    reset = pyqtSignal()

    def __init__(self, pal: Palette, entries: Sequence[Entry]):
        super().__init__(pal, "Settings", large=True)
        pages = self.section()
        for i, entry in enumerate(entries):
            chevron = Icon("chev-right", pal.chevron, 15 if TOUCH else 13)
            badge = Badge(entry.glyph, entry.colour, BADGE)
            row = pages.add(Row(entry.name, control=chevron, icon=badge, clickable=True))
            row.clicked.connect(lambda i=i: self.picked.emit(i))
        actions = self.section(
            note="Changes are saved as you make them. Undo Changes goes back to the settings "
            "as they were when you opened this tab."
        )
        self.undo_row = actions.add(Row(UNDO, clickable=True))
        self.undo_row.clicked.connect(self.undo)
        reset = actions.add(Row(RESET, clickable=True))
        reset.title.setObjectName("rtDanger")
        reset.clicked.connect(self.reset)
        self.finish(wide=False)

    def can_undo(self, can: bool) -> None:
        self.undo_row.setEnabled(can)
        name = "rtLink" if can else "rtTitle"
        if self.undo_row.title.objectName() != name:
            self.undo_row.title.setObjectName(name)
            restyled(self.undo_row.title)


class BackButton(KeyFocus, QAbstractButton):
    """iOS 26's: a chevron alone on a round glass button."""

    def __init__(self, pal: Palette):
        super().__init__()
        self.pal = pal
        across = (42 if TOUCH else 30) + 4  # with room for the shadow
        self.setFixedSize(across, across)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setToolTip("Settings")
        self.setAccessibleName("Back")

    def paintEvent(self, e) -> None:
        p = painter(self)
        across = self.width() - 4.0
        disc = QRectF(2, 1.5, across, across)
        p.setPen(Qt.PenStyle.NoPen)
        if not self.pal.night:
            for grow, alpha in ((1.5, 10), (0.75, 16)):
                p.setBrush(QColor(0, 0, 0, alpha))
                p.drawEllipse(disc.adjusted(-grow / 2, -grow / 2 + 1.2, grow / 2, grow / 2 + 1.2))
        p.setBrush(self.pal.pressed if self.isDown() else self.pal.glass)
        p.setPen(QPen(self.pal.glass_rim, 1))
        p.drawEllipse(disc.adjusted(0.5, 0.5, -0.5, -0.5))
        size = across * 0.5
        chevron = QRectF(disc.center().x() - size / 2 - across * 0.03, disc.center().y() - size / 2, size, size)
        paint_glyph(p, "chev-left", chevron, self.pal.fg, 2.6 if TOUCH else 2.2)
        ring = QPainterPath()
        ring.addEllipse(disc.adjusted(1, 1, -1, -1))
        self.paint_ring(p, ring)


class Header(QWidget):
    """Above a page in a narrow window."""

    back = pyqtSignal()

    def __init__(self, pal: Palette):
        super().__init__()
        self.setFixedHeight(54 if TOUCH else 40)
        side = 10 if TOUCH else 8
        grid = QGridLayout(self)
        grid.setContentsMargins(side, 2, side, 2)
        button = BackButton(pal)
        button.clicked.connect(lambda _=False: self.back.emit())
        self.title = QLabel("")
        self.title.setObjectName("rtHeadTitle")
        grid.addWidget(button, 0, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        grid.addWidget(self.title, 0, 1, Qt.AlignmentFlag.AlignCenter)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(2, 1)
        grid.setColumnMinimumWidth(2, button.width())  # so that the name is in the middle
