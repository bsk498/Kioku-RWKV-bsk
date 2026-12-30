"""Layout problems a picture can hide: widgets drawn on top of each other,
text cut short by a widget smaller than its text, and widgets that run past
the parent that clips them. Used by audit44.py (the kit's pages and Anki's
windows) and rt_rwkv's tests (its Settings tab).

    from overlaps import issues
    for line in issues(window): print(line)
"""
from __future__ import annotations

from aqt.qt import (QAbstractButton, QAbstractScrollArea, QAbstractSpinBox, QComboBox, QFocusFrame, QLabel,
                    QLineEdit, QMenu, QRect, QRubberBand, QScrollBar, QSizeGrip, QSlider, QStackedWidget, Qt,
                    QWidget)

LEAVES = (QLabel, QAbstractButton, QLineEdit, QComboBox, QAbstractSpinBox, QSlider)
SKIP = (QScrollBar, QSizeGrip, QRubberBand, QFocusFrame, QMenu)
SLACK = 2  # px of overlap or overflow allowed (antialiased rims, 1 px rounding)


def _name(w: QWidget) -> str:
    text = ""
    for attr in ("text", "placeholderText", "currentText", "title"):
        getter = getattr(w, attr, None)
        if callable(getter):
            try:
                value = getter()
            except TypeError:
                continue
            if isinstance(value, str) and value.strip():
                text = value.strip().replace("\n", " ")[:32]
                break
    name = w.objectName()
    return f"{type(w).__name__}{'#' + name if name else ''}{' ' + repr(text) if text else ''}"


def _shown(w: QWidget) -> bool:
    return w.isVisible() and not w.isWindow() and not isinstance(w, SKIP) and w.width() > 0 and w.height() > 0


def _clear(w: QWidget) -> bool:
    """A widget that paints nothing of its own and takes no touch (an overlay
    the kit places over others on purpose)."""
    return w.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents) or bool(w.property("kcOverlay"))


def _visible_children(w: QWidget) -> list[QWidget]:
    return [c for c in w.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly) if _shown(c)]


def _is_leaf(w: QWidget) -> bool:
    return isinstance(w, LEAVES) and not any(isinstance(c, LEAVES) for c in _visible_children(w))


def _clips(parent: QWidget) -> bool:
    """Children past this parent's edge are cut off (a scroll viewport's
    content and a stacked page holder are meant to be bigger)."""
    if isinstance(parent, QStackedWidget):
        return False
    grand = parent.parentWidget()
    if isinstance(grand, QAbstractScrollArea) and grand.viewport() is parent:
        return False
    return True


def _squeezed(w: QWidget) -> str | None:
    if isinstance(w.parentWidget(), QLineEdit) and isinstance(w, QAbstractButton):
        return None  # a field's own icon button (search, clear): Qt sizes it to the field
    if isinstance(w, QLabel):
        if not w.text() or w.pixmap() is not None and not w.pixmap().isNull():
            return None
        if w.textFormat() == Qt.TextFormat.RichText or Qt.mightBeRichText(w.text()):
            if w.wordWrap():
                need = w.heightForWidth(w.width())
                return f"text needs {need} px tall, has {w.height()}" if need > w.height() + SLACK else None
            return None
        inner = w.contentsRect()
        if w.wordWrap():
            need = w.heightForWidth(w.width())
            if need > w.height() + SLACK:
                return f"wrapped text needs {need} px tall, has {w.height()}"
            return None
        fm = w.fontMetrics()
        lines = w.text().split("\n")
        need_w = max(fm.horizontalAdvance(line) for line in lines) + w.margin() * 2 + w.indent() * (w.indent() > 0)
        if need_w > inner.width() + SLACK:
            return f"text needs {need_w} px wide, has {inner.width()}"
        need_h = fm.height() * len(lines)
        if need_h > inner.height() + SLACK + 2:
            return f"text needs {need_h} px tall, has {inner.height()}"
        return None
    if isinstance(w, QLineEdit):  # a field scrolls its text sideways; only its height counts
        need = w.fontMetrics().height()
        return f"text {need} px tall in {w.height()}" if need > w.height() + SLACK else None
    hint = w.minimumSizeHint()
    if not hint.isValid():
        return None
    short_w = hint.width() - w.width()
    short_h = hint.height() - w.height()
    if isinstance(w, QSlider):
        short_w = 0  # a slider is any length
    if short_w > SLACK or short_h > SLACK:
        return f"smaller than it needs: {w.width()}×{w.height()} < {hint.width()}×{hint.height()}"
    return None


def issues(root: QWidget) -> list[str]:
    """Problems in root's shown widgets, one line each."""
    found: list[str] = []
    stack = [root]
    while stack:
        parent = stack.pop()
        kids = _visible_children(parent)
        stack.extend(kids)
        box = parent.rect()
        for c in kids:
            g = c.geometry()
            if _clips(parent) and not _clear(c):
                over = max(box.left() - g.left(), g.right() - box.right(), box.top() - g.top(), g.bottom() - box.bottom())
                if over > SLACK and (g & box).isValid():
                    found.append(f"runs {over} px past {_name(parent)}: {_name(c)} {_rect(g)} in {_rect(box)}")
                elif over > SLACK and not (g & box).isValid():
                    found.append(f"outside {_name(parent)} entirely: {_name(c)} {_rect(g)}")
            if _is_leaf(c):
                why = _squeezed(c)
                if why:
                    found.append(f"cut short: {_name(c)} ({why}) in {_name(parent)}")
        solid = [c for c in kids if not _clear(c)]
        for i, a in enumerate(solid):
            for b in solid[i + 1:]:
                both = a.geometry() & b.geometry()
                if both.width() > SLACK and both.height() > SLACK:
                    # one drawn as the other's background (a card behind its rows) is a design, not a clash
                    if (a.geometry().contains(b.geometry()) or b.geometry().contains(a.geometry())) and not (
                            _is_leaf(a) and _is_leaf(b)):
                        continue
                    found.append(f"overlap {both.width()}×{both.height()} in {_name(parent)}: "
                                 f"{_name(a)} {_rect(a.geometry())} / {_name(b)} {_rect(b.geometry())}")
    return found


def _rect(r: QRect) -> str:
    return f"[{r.x()},{r.y()} {r.width()}×{r.height()}]"
