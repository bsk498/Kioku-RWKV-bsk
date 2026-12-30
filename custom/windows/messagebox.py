"""Anki's message boxes as alerts: no icon, a short text as the title, the text wrapped to the panel and the buttons
across it.

QMessageBox sizes itself, in setText and at every layout request after: narrower than half the screen it takes the
text's wrapping off (cut off at the panel's edge, sideways and on an iPad), and with a long text it is taller than the
screen, its buttons below the bottom. So the kit fits it, and takes its layout requests (BoxAlert.relayout)."""

from __future__ import annotations

from typing import Any

from aqt.qt import QDialogButtonBox, QGridLayout, QLabel, QMessageBox, QPushButton, QSize, QSpacerItem, Qt

from .alertpanel import PAD, SHADOW, SHORT, TITLED, TOP, Alert, lay_buttons, panel_width
from .parts import repolish

LONG = 240  # characters: a text over this reads from the left, not centred
_NO_LIMIT = 16777215  # Qt's
_Std = QMessageBox.StandardButton


class BoxAlert(Alert):
    fitted: tuple[Any, ...] | None = None  # the texts and buttons it was fitted with, once Kioku's pass came
    goes = False  # it is freed once answered: Anki's stay with their parent, hidden, and take part in every restyling

    def shown(self) -> None:
        box = self.w
        if not self.goes:
            self.goes = True
            box.finished.connect(box.deleteLater)
        if box.icon() != QMessageBox.Icon.NoIcon or not box.iconPixmap().isNull():
            box.setIcon(QMessageBox.Icon.NoIcon)
        inner = box.layout().contentsMargins()  # (Qt's own, to come to the same insets as the other alerts')
        box.setContentsMargins(
            SHADOW + PAD - inner.left(),
            SHADOW + TOP - inner.top(),
            SHADOW + PAD - inner.right(),
            SHADOW + PAD - inner.bottom(),
        )
        for button in box.findChildren(QPushButton):
            # (a tap that gives a button the focus makes it the box's default: the grey one tapped turned blue. A
            # keyboard's Tab still reaches them.)
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        label, more = _labels(box)
        if label is None:
            return
        text = label.text() or ""
        lines = text.count("\n")
        label.setProperty(TITLED, len(text) <= SHORT and "\n" not in text.strip() and "<br" not in text.lower())
        label.setWordWrap(True)
        side = Qt.AlignmentFlag.AlignLeft if len(text) > LONG or lines > 3 else Qt.AlignmentFlag.AlignHCenter
        label.setAlignment(side | Qt.AlignmentFlag.AlignTop)
        repolish(label)
        if more is not None:
            more.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            repolish(more)

    def relayout(self) -> bool:
        if self.fitted is None or not self.w.isVisible():
            return False  # (Qt's own size until Kioku's pass)
        if self.fitted != self._says():
            import kioku.windows as windows

            self.fit(windows._available())
        return True

    def _says(self) -> tuple[Any, ...]:
        box = self.w
        buttons = tuple(b.text() for b in box.findChildren(QPushButton) if not b.isHidden())
        return box.text(), box.informativeText(), buttons

    def fit(self, avail: Any) -> None:
        """At the alert's width, as tall as it needs, in the middle of avail. What is too tall for it has its text cut
        short: its buttons stay on the screen."""
        import kioku.windows as windows

        box, width = self.w, panel_width(avail.width()) + 2 * SHADOW
        outer, own = box.contentsMargins(), box.layout().contentsMargins()
        inner = max(120, width - outer.left() - outer.right() - own.left() - own.right())
        _no_icon_column(box)
        labels = [label for label in _labels(box) if label is not None]
        buttons = box.findChild(QDialogButtonBox)
        for label in labels:
            label.setMaximumHeight(_NO_LIMIT)  # (cut by an earlier fit)
        for _ in range(3):
            for label in labels:
                label.setFixedWidth(inner)
            if buttons is not None:
                lay_buttons(buttons, inner)
            box.setText(box.text())  # QMessageBox works its size out again, at once
            over = box.width() - width
            if over <= 0:
                break
            inner -= over  # (what its grid adds beyond the margins)
        for label in labels:
            if not label.wordWrap():  # (QMessageBox took it off; setting it lays the box out again)
                label.setWordWrap(True)
        room = avail.height() - 2 * windows.CARD_MARGIN
        height = _height(box, width)
        if height > room and labels:
            text = labels[0]
            line = max(1, text.fontMetrics().lineSpacing())
            keep = text.heightForWidth(inner) - (height - room)
            text.setMaximumHeight(max(line, keep // line * line))  # (whole lines)
            height = _height(box, width)
        size = QSize(width, min(height, room))
        box.setFixedSize(size)
        windows._center(box, size, avail)
        self.fitted = self._says()


def _labels(box: Any) -> tuple[Any, Any]:
    """Its text, and the smaller one some boxes have under it."""
    return tuple(box.findChild(QLabel, name) for name in ("qt_msgbox_label", "qt_msgbox_informativelabel"))


def _height(box: Any, width: int) -> int:
    lay = box.layout()
    lay.activate()
    return lay.totalHeightForWidth(width) if lay.hasHeightForWidth() else lay.totalMinimumSize().height()


def _no_icon_column(box: Any) -> None:
    """Qt keeps the icon's column (a spacer and a gap) without an icon: text and buttons would sit off centre."""
    lay = box.layout()
    if not isinstance(lay, QGridLayout):
        return
    for i in range(lay.count()):
        item = lay.itemAt(i)
        if isinstance(item, QSpacerItem) and lay.getItemPosition(i)[1] == 0 and item.sizeHint().width() > 0:
            item.changeSize(0, 0)
            lay.setHorizontalSpacing(0)
            lay.invalidate()


def _asks(icon: Any, buttons: Any) -> Any:
    """One of QMessageBox's static functions. Qt's own make their box in C++, out of the kit's reach."""

    def ask(
        parent: Any,
        title: str,
        text: str,
        buttons: Any = buttons,
        defaultButton: Any = _Std.NoButton,  # noqa: N803 (Qt's name)
    ) -> Any:
        box = Box(icon, title, text, buttons, parent)
        default = box.button(defaultButton) if defaultButton != _Std.NoButton else None
        if default is not None:
            box.setDefaultButton(default)
        box.exec()
        clicked = box.clickedButton()
        answer = box.standardButton(clicked) if clicked is not None else _Std.Cancel
        box.deleteLater()  # (as Qt's; with a parent it would stay, hidden, with its native window)
        return answer

    return staticmethod(ask)


class Box(QMessageBox):
    """What Anki's modules get as QMessageBox: the static functions make boxes the kit can dress."""

    question = _asks(QMessageBox.Icon.Question, _Std.Yes | _Std.No)
    information = _asks(QMessageBox.Icon.Information, _Std.Ok)
    warning = _asks(QMessageBox.Icon.Warning, _Std.Ok)
    critical = _asks(QMessageBox.Icon.Critical, _Std.Ok)
