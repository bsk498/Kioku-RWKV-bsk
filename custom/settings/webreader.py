"""One of Settings' pages as the web page takes it, and a finger there on the row or the widget it is.

The kit's own pages are rows from the start (rows.Page). Anki's and Kioku's keep their widgets, which their code fills
in and saves from, and are read off them (forms.Form): nothing here knows a setting by name, so a switch that a new
Kioku or RWKV build adds to one of their pages is a row on the page without a change to the kit.
"""

from __future__ import annotations

from typing import Any

from aqt.qt import QCheckBox, QComboBox, QLabel, QLineEdit, QPointF, QPushButton, QSpinBox

from ..core.state import unmarked
from . import pictures, rows
from .forms import Form


class Unsuited(Exception):
    """A widget no row can stand for: the page is shown by its own widgets."""


class Reader:
    """One page as rows. ids: row or control number -> the row (rows.Row) or the widget."""

    down = 0  # how far down the page the next row is, at least (rows.Page.tell)
    left = False  # a picture was left out: it is out of sight

    def __init__(self, width: int, pics: dict[str, Any], seen: float = 0) -> None:
        """seen: how much of the page is on the screen. What is further down has no picture yet. (0: all have theirs)"""
        self.width, self.pics, self.seen = width, pics, seen
        self.ids: dict[int, Any] = {}
        self.new: dict[str, str] = {}  # pictures the page doesn't have yet

    def page(self, top: Any) -> dict[str, Any]:
        page = getattr(top, "kc_page", None)
        if page is not None:
            return page.tell(self)
        form = Form.of(top)
        if form is None:
            raise Unsuited(type(top).__name__)
        out: list[dict[str, Any]] = []
        form.tell(self, out)
        return {"key": self.id(top), "pin": None, "b": out}

    def id(self, w: Any) -> int:
        key = w.property("kcId")
        if key is None:
            key = next(rows.numbers)
            w.setProperty("kcId", key)
        self.ids[int(key)] = w
        return int(key)

    @staticmethod
    def label(w: Any) -> str:
        text = w.text()
        out = rows.said(text)
        return unmarked(text) if out is text and w.buddy() is not None else out

    def image(self, pm: Any) -> str:
        """An icon: sent once, known by its pixmap."""
        key = f"i{pm.cacheKey()}"
        if key not in self.pics:
            self.pics[key] = True
            self.new[key] = pictures.png(pm.toImage())
        return key

    def picture(self, w: Any, width: int) -> dict[str, Any]:
        """A widget that draws itself."""
        key = self.id(w)
        later = 0 < self.seen < self.down
        name, tall = pictures.of(w, key, width, self.pics, self.new, later)
        self.left = self.left or not name
        row: dict[str, Any] = {
            "k": "pic",
            "id": key,
            "w": width,
            "h": tall,
            "src": name,
            "name": w.accessibleName(),
            "e": w.isEnabled(),
        }
        if hasattr(w, "chips") and hasattr(w, "begin"):  # (a finger on one of these drags it)
            row["hot"] = [[r.x() - 3, r.y() - 8, r.width() + 6, r.height() + 16] for r in w.chips().values()]
        return row

    def control(self, w: Any) -> dict[str, Any] | None:
        """One of Anki's or Kioku's controls. None: there is nothing on it."""
        e = w.isEnabled()
        if isinstance(w, QCheckBox):
            return {"k": "sw", "id": self.id(w), "v": w.isChecked(), "e": e}
        if isinstance(w, QSpinBox):
            return {
                "k": "num",
                "id": self.id(w),
                "v": w.value(),
                "lo": w.minimum(),
                "hi": w.maximum(),
                "step": w.singleStep(),
                "pre": w.prefix(),
                "suf": w.suffix(),
                "zero": w.specialValueText(),
                "e": e,
            }
        if isinstance(w, QComboBox) and w.isEditable():
            line = w.lineEdit()
            return self.control(line) if line is not None else None
        if isinstance(w, QComboBox):
            texts = [w.itemText(i) for i in range(w.count())]
            return {"k": "sel", "id": self.id(w), "v": w.currentIndex(), "o": texts, "e": e}
        if isinstance(w, QLineEdit):
            return {
                "k": "text",
                "id": self.id(w),
                "v": w.text(),
                "ph": w.placeholderText(),
                "e": e,
                "pw": w.echoMode() != QLineEdit.EchoMode.Normal,
                "ro": w.isReadOnly(),
            }
        if isinstance(w, QPushButton):
            return {"k": "btn", "id": self.id(w), "t": rows.plain(w.text()), "e": e} if w.text() else None
        if isinstance(w, QLabel):
            return {"k": "val", "id": self.id(w), "t": self.label(w), "e": True} if w.text() else None
        return None


def act(w: Any, what: str, v: Any) -> None:
    """What a finger did to a row, done to what it stands for, as if that had been touched."""
    if not w.isEnabled():
        return
    if isinstance(w, rows.Row):
        w.act(what, v)
    elif what == "click":
        w.click()
    elif what == "set" and isinstance(w, QCheckBox):
        if w.isChecked() != bool(v):
            w.click()
    elif what == "set" and isinstance(w, QSpinBox):
        w.setValue(int(v))
        w.editingFinished.emit()
    elif what == "pick" and isinstance(w, QComboBox):
        if w.currentIndex() != int(v):
            w.setCurrentIndex(int(v))
            w.activated.emit(int(v))
    elif what == "pick":  # a palette
        w.set_value(v)
        w.chosen(str(v))
    elif what == "text" and isinstance(w, QLineEdit) and not w.isReadOnly():
        if w.text() != str(v):
            w.setText(str(v))
            w.textEdited.emit(str(v))
    elif what == "done" and isinstance(w, QLineEdit):
        w.editingFinished.emit()
    elif what == "order":
        w.kc_order([str(k) for k in v])
    elif what == "down":
        w.begin(QPointF(*v))
    elif what == "move":
        w.move_to(QPointF(*v))
    elif what == "end":
        w.move_to(QPointF(*v))  # (the steps on the way may have been left out: `drag` in web/settings/base.js)
        w.end()
