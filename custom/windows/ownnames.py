"""An add-on's window that keeps something of its own under the name of one of Qt's functions.

`self.parent = mw` and `self.layout = QVBoxLayout()` are common in add-ons: nothing on a computer calls the functions
they hide. Kioku does, of every window as it opens and each time the room on the screen changes, and got "'AnkiQt'
object is not callable" (Review Heatmap's settings).

So while Kioku fits a window, such a name goes by who asks: Kioku's code and the kit's get Qt's function, the add-on's
code what it has put there. It is a descriptor in the object's class, which Python asks before the object itself. Qt
looks into the class too, for a function of Python's in place of its own, and gets its own.
"""

from __future__ import annotations

import contextlib
import inspect
import re
import sys
from collections.abc import Callable, Iterable, Iterator
from functools import lru_cache
from types import FunctionType
from typing import Any

from aqt.qt import (
    QApplication,
    QLayout,
    QObject,
    QScrollArea,
    QWidget,
    pyqtBoundSignal,
    pyqtProperty,
    pyqtSignal,
    sip,
)

from ..core import patch

_QT = type(inspect.getattr_static(QWidget, "layout"))  # what a function of Qt's is in its class
_NOTHING = object()
_OURS = re.compile(r"kioku\b").match

# What Qt looks for in Python's classes, besides every "…Event" (the virtual functions of PyQt 6.11's .sip files)
_OF_WIDGETS = frozenset(
    """
    accept backward canInsertFromMimeData checkStateSet cleanupPage clear closeEditor commitData connectNotify
    createColumn createHandle createMimeDataFromSelection createPopupMenu createWindow currentChanged dataChanged
    dateTimeFromText devType disconnectNotify doSetSource done drawBackground drawBranches drawContents
    drawForeground drawRow dropMimeData edit editorDestroyed event eventFilter exec fixup focusNextPrevChild forward
    hasHeightForWidth heightForWidth hidePopup hitButton home horizontalOffset horizontalScrollbarAction
    horizontalScrollbarValueChanged indexAt initPainter initStyleOption initStyleOptionForIndex initViewItemOption
    initializePage inputMethodQuery insertFromMimeData isComplete isIndexHidden itemDelegateForIndex itemInserted
    itemRemoved keyboardSearch loadResource metric mimeData mimeTypes minimumSizeHint minimumTabSizeHint moveCursor
    nextCheckState nextId open paintCell paintEngine paintSection reject reload reset rowsAboutToBeRemoved
    rowsInserted scrollContentsBy scrollTo sectionSizeFromContents selectAll selectedIndexes selectionChanged
    selectionCommand setModel setRootIndex setSelection setSelectionModel setVisible setupViewport sharedPainter
    showPopup sizeHint sizeHintForColumn sizeHintForRow sliderChange startDrag stepBy stepEnabled
    supportedDropActions tabInserted tabLayoutChange tabRemoved tabSizeHint text textFromDateTime textFromValue
    updateEditorData updateEditorGeometries updateGeometries validate validateCurrentPage validatePage valueFromText
    verticalOffset verticalScrollbarAction verticalScrollbarValueChanged viewportSizeHint visualRect
    visualRegionForSelection
    """.split()  # noqa: SIM905
)
_OF_LAYOUTS = frozenset(
    """
    addItem connectNotify controlTypes count disconnectNotify event eventFilter expandingDirections geometry
    hasHeightForWidth heightForWidth indexOf invalidate isEmpty itemAt layout maximumSize minimumHeightForWidth
    minimumSize replaceWidget setGeometry setSpacing sizeHint spacerItem spacing takeAt widget
    """.split()  # noqa: SIM905
)


class _Name:
    def __init__(self, own: type, name: str) -> None:
        self.own, self.name = own, name
        self.was = vars(own).get(name, _NOTHING)

    def _in_class(self, cls: type) -> Any:
        """What the class has under this name otherwise."""
        if self.was is not _NOTHING:
            return self.was
        above = cls.__mro__[cls.__mro__.index(self.own) + 1 :]
        there = next(vars(c)[self.name] for c in above if self.name in vars(c))
        return there._in_class(cls) if type(there) is _Name else there

    def _by_super(self, cls: type) -> bool:
        """super() asks: a class before this one has the name too, and else it is that one that is asked."""
        before = cls.__mro__[: cls.__mro__.index(self.own)]
        return any(type(vars(c).get(self.name)) is _Name for c in before)

    def __get__(self, obj: Any, cls: Any = None) -> Any:
        if obj is not None:
            cls = type(obj)  # (Qt gives the class it found this in)
        there, name = self._in_class(cls), self.name
        its_own = obj is not None and name in vars(obj) and not hasattr(type(there), "__set__")
        if its_own := its_own and not self._by_super(cls):
            there = vars(obj)[name]
        if obj is not None and not _OURS(cls.__module__):
            asks = sys._getframe(1)
            # (Qt's look into the class comes from whatever code called Qt, which doesn't have the name in it)
            by_qt = name not in asks.f_code.co_names and _qt_looks_for(cls, name)
            if (by_qt and type(there) is _QT) or (
                _hides(there) and (by_qt or _OURS(str(asks.f_globals.get("__name__"))))
            ):
                return _qts(cls, name).__get__(obj, cls)
        return there if its_own or not hasattr(type(there), "__get__") else there.__get__(obj, cls)

    def __set__(self, obj: Any, value: Any) -> None:
        there = self._in_class(type(obj))
        if hasattr(type(there), "__set__"):
            there.__set__(obj, value)
        else:
            vars(obj)[self.name] = value

    def __delete__(self, obj: Any) -> None:
        there = self._in_class(type(obj))
        if hasattr(type(there), "__delete__"):
            there.__delete__(obj)
        elif self.name in vars(obj):
            del vars(obj)[self.name]
        else:
            raise AttributeError(self.name)

    def put_back(self) -> None:
        if vars(self.own).get(self.name) is not self:  # (the add-on has put something else there)
            return
        if self.was is _NOTHING:
            delattr(self.own, self.name)
        else:
            setattr(self.own, self.name, self.was)


@lru_cache(4096)
def _qts(cls: type, name: str) -> Any:
    """Qt's function of that name, whatever hides it."""
    of_qt = [c for c in cls.__mro__ if c.__module__.startswith("PyQt")]
    if not of_qt or not hasattr(of_qt[0], name):  # (PyQt fills its classes only as they are asked)
        return None
    there = (vars(c)[name] for c in of_qt if name in vars(c))
    there = (t.was if type(t) is _Name else t for t in there)
    there = next((t for t in there if t is not _NOTHING), None)
    return there if isinstance(there, (_QT, FunctionType)) else None  # (Kioku has put some of its own in their place)


def _qt_looks_for(cls: type, name: str) -> bool:
    return name.endswith("Event") or name in (_OF_LAYOUTS if issubclass(cls, QLayout) else _OF_WIDGETS)


def _hides(value: Any) -> bool:
    return not callable(value) or isinstance(value, (pyqtSignal, pyqtBoundSignal, pyqtProperty))


def _hidden_in(cls: type) -> Iterator[str]:
    """The names of Qt's that the add-on's classes have something else under."""
    seen = set()
    for own in cls.__mro__:
        if own.__module__.startswith(("PyQt", "sip", "builtins")):
            continue
        for name, value in vars(own).items():
            if type(value) is _Name:
                value = value.was
            if value is not _NOTHING and name not in seen:
                seen.add(name)
                if _hides(value) and not isinstance(value, classmethod) and _qts(cls, name) is not None:
                    yield name


def _objects(widgets: Iterable[Any], and_in_them: bool) -> Iterator[Any]:
    for w in widgets:
        above = w
        while above is not None:
            yield above
            above = QObject.parent(above)
        if and_in_them:
            yield from QObject.findChildren(w, QWidget)
            yield from QObject.findChildren(w, QLayout)


@contextlib.contextmanager
def callable_names(widgets: Iterable[Any], and_in_them: bool = False) -> Iterator[None]:
    """Within it Kioku can call Qt's functions of these, of what they belong to, and of all in them."""
    hidden: dict[tuple[type, str], None] = {}  # (in their order)
    classes = set()
    for obj in _objects(widgets, and_in_them):
        cls = type(obj)
        if _OURS(cls.__module__):  # (they know what they call what)
            continue
        if cls not in classes:
            classes.add(cls)
            hidden.update(((cls, name), None) for name in _hidden_in(cls))
        for name, value in vars(obj).items():
            if _hides(value) and _qts(cls, name) is not None:
                hidden[cls, name] = None
    put: list[_Name] = []
    try:
        for cls, name in hidden:
            if type(vars(cls).get(name)) is not _Name:  # (else one within the other)
                put.append(_Name(cls, name))
                setattr(cls, name, put[-1])
        yield
    finally:
        for mine in reversed(put):
            mine.put_back()


def _around(owner: Any, name: str, whom: Callable[..., Iterable[Any]], and_in_them: bool = False) -> None:
    def fits(plain: Any, *args: Any, **kwargs: Any) -> Any:
        widgets = [w for w in whom(*args) if isinstance(w, QWidget) and not sip.isdeleted(w)]
        with callable_names(widgets, and_in_them):
            return plain(*args, **kwargs)

    patch.around(owner, name)(fits)


def _page(tabs: Any) -> Iterator[Any]:
    yield (page := tabs.currentWidget())
    if isinstance(page, QScrollArea):
        yield QScrollArea.widget(page)


def install() -> None:
    import kioku.windows as windows

    manager = windows.WindowManager
    _around(manager, "_adopt", lambda _self, w, *_early: [w], and_in_them=True)
    _around(manager, "_layout", lambda _self, w: [w])
    _around(manager, "_refill", lambda _self, w: [w])
    _around(manager, "_recenter_cards", lambda _self: QApplication.topLevelWidgets())
    _around(windows.TitleBar, "update_title", lambda bar: [bar._window])
    _around(windows, "_relayout_page", _page)
    _around(windows, "_back", lambda w: [w])
