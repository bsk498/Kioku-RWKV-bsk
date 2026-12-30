"""One filter for the app's events in place of Kioku's four or five.

Every Qt event in the app goes through each filter installed on the application, in Python, on the main thread. Kioku
has its window manager, the popup and window-order watchers, the Done bar and (from 0.2.14) the review redraw's
watcher; Anki the mouse cursor over buttons, nothing on a phone. They are taken off, and one filter hands each of them
only the types of event it handles. 3,000 events beside a busy Python thread took 6.7 s with all of them, 0.42 s with
one (offscreen; Python's switch interval of speed.py included).

What a filter does is read from its own source, so that a changed Kioku is never served worse than by itself:

- one that mentions a type not listed in KIOKUS, or whose source can't be read, stays installed as it was;
- a type it acts on only for windows is passed on only for windows: hundreds a tap go to the widgets inside one.

Most events are paints, moves and timers. PyQt gives each type its own class, so those leave after one look at the
class. Filters that are made later are taken in at the next change of screen. Part of speed.py's switch.
"""

from __future__ import annotations

import ast
import functools
import inspect
import logging
import re
import sys
import textwrap
from collections.abc import Callable, Iterator
from typing import Any

from aqt import qt
from aqt.qt import QApplication, QEvent, QObject, QWidget

from ..config import on
from ..core import guard

logger = logging.getLogger(__name__)

Handler = Callable[[Any, Any], bool]

# Where Kioku keeps its filters, and the types each handles; the last installed first, as Qt calls them.
KIOKUS = (
    ("kioku.webengine", "_window_order", {"Show"}),
    ("kioku.webengine", "_popup_watcher", {"Show", "Hide"}),
    ("kioku_platform.donebar", "_filter", {"InputMethodQuery"}),
    (
        "kioku.windows",
        "_manager",
        {"KeyPress", "KeyRelease", "Show", "Resize", "WindowTitleChange", "DynamicPropertyChange"},
    ),
)
REDRAW = "kioku.reviewredraw"  # its watcher is a child of the main window and kept nowhere else

# The class PyQt gives an event of each of these types (a type without one of its own, and any made in Python: QEvent).
EVENT_CLASSES = {
    "Show": "QShowEvent",
    "Hide": "QHideEvent",
    "Resize": "QResizeEvent",
    "KeyPress": "QKeyEvent",
    "KeyRelease": "QKeyEvent",
    "InputMethodQuery": "QInputMethodQueryEvent",
    "DynamicPropertyChange": "QDynamicPropertyChangeEvent",
    "WindowTitleChange": "QEvent",
}

_one: Dispatcher | None = None
_cursor_off = False  # Anki's own filter, on iOS


# --- what a filter does, from its source ----------------------------------------------------------------------------


@functools.cache
def _types_in(cls: type) -> set[str] | None:
    """The event types a filter class mentions; None: its source can't be read."""
    try:
        return set(re.findall(r"QEvent\.Type\.(\w+)", inspect.getsource(cls.eventFilter)))
    except (OSError, TypeError, AttributeError):
        return None


class _Source:
    """An eventFilter(self, obj, evt), read to say when it can act.

    Anything here that isn't understood counts as acting: a filter changed in a later Kioku gets every event of its
    types.
    """

    HARMLESS = {"type", "isinstance", "isWindow", "windowType", "isdeleted"}  # calls that change nothing

    def __init__(self, function: ast.FunctionDef) -> None:
        self.obj, self.evt = function.args.args[1].arg, function.args.args[2].arg
        documented = ast.get_docstring(function, clean=False) is not None
        self.body = function.body[1:] if documented else function.body
        self.kinds: set[str] = set()  # names given the event's type (kind = evt.type())

    def _asks_type(self, node: ast.AST) -> bool:
        return isinstance(node, ast.Call) and ast.unparse(node.func) == f"{self.evt}.type"

    def _types(self, test: ast.expr) -> set[str] | None:
        """What `kind == QEvent.Type.X` or `kind in (…)` lets through; None: another kind of test."""
        if not isinstance(test, ast.Compare) or len(test.ops) != 1 or not isinstance(test.ops[0], (ast.Eq, ast.In)):
            return None
        if not (self._asks_type(test.left) or isinstance(test.left, ast.Name) and test.left.id in self.kinds):
            return None
        right = test.comparators[0]
        items = [ast.unparse(i) for i in (right.elts if isinstance(right, (ast.Tuple, ast.Set, ast.List)) else [right])]
        names = {i.rsplit(".", 1)[-1] for i in items if i.startswith("QEvent.Type.")}
        return names if len(names) == len(items) else None

    def _for_windows(self, test: ast.expr) -> bool:
        """True only for a window (a popup is one)."""
        return ast.unparse(test) in (f"{self.obj}.isWindow()", f"{self.obj}.windowType() == Qt.WindowType.Popup")

    def _harmless(self, test: ast.expr) -> bool:
        calls = (node.func for node in ast.walk(test) if isinstance(node, ast.Call))
        return all((getattr(f, "attr", None) or getattr(f, "id", "")) in self.HARMLESS for f in calls)

    def _branches(self, body: list[ast.stmt]) -> Iterator[ast.expr | None]:
        """The tests before something is done; None: something is done whatever the event."""
        for step in body:
            if isinstance(step, ast.If):
                if not self._returns_false(step.body):
                    yield step.test
                elif not self._harmless(step.test):
                    yield None
                yield from self._branches(step.orelse)
            elif isinstance(step, ast.Assign) and self._asks_type(step.value) and isinstance(step.targets[0], ast.Name):
                self.kinds.add(step.targets[0].id)
            elif not self._returns_false([step]):
                yield None

    @staticmethod
    def _returns_false(body: list[ast.stmt]) -> bool:
        step = body[0] if len(body) == 1 else None
        return isinstance(step, ast.Return) and isinstance(step.value, ast.Constant) and step.value.value is False

    def _can_act(self, test: ast.expr, kind: str) -> bool:
        """Whether this can be true, or do something on the way, for such an event to a widget inside a window."""
        parts = test.values if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.And) else [test]
        for part in parts:
            through = self._types(part)
            if self._for_windows(part) or (through is not None and kind not in through):
                return False
            if through is None and not self._harmless(part):
                return True
        return True

    def only_windows(self, types: set[str]) -> set[str]:
        tests = list(self._branches(self.body))
        if None in tests:
            return set()
        return {kind for kind in types if not any(self._can_act(test, kind) for test in tests if test is not None)}


def _window_types(cls: type, types: set[str]) -> set[str]:
    """Of the types a filter handles, those it does nothing with unless the object is a window."""
    try:
        function = ast.parse(textwrap.dedent(inspect.getsource(cls.eventFilter))).body[0]
        assert isinstance(function, ast.FunctionDef)
        return _Source(function).only_windows(types)
    except Exception:  # (no source, or not a function as expected)
        return set()


# --- the one filter -------------------------------------------------------------------------------------------------


class _AnyClass(set):
    def __contains__(self, item: Any) -> bool:
        return True


class Dispatcher(QObject):
    def __init__(self, app: QApplication) -> None:
        super().__init__(app)
        self.taken: list[QObject] = []
        self.routes: dict[Any, list[Handler]] = {}  # each type's filters, in the order Qt called them
        self.windows: set[tuple[Any, Handler]] = set()  # (type, filter) only for windows
        self.plan: dict[Any, tuple[tuple[Handler, bool], ...]] = {}  # the two above as eventFilter reads them
        self.classes: set[Any] = {QEvent}

    def add(self, obj: Any, types: set[str]) -> None:
        only_windows = _window_types(type(obj), types)
        for name in types:
            kind = getattr(QEvent.Type, name)
            self.routes.setdefault(kind, []).append(obj.eventFilter)
            if name in only_windows:
                self.windows.add((kind, obj.eventFilter))
            cls = getattr(qt, EVENT_CLASSES.get(name, ""), None)
            if cls is None:  # a type not known here: every event's type is read
                self.classes = _AnyClass()
            else:
                self.classes.add(cls)
        self.taken.append(obj)
        self.replan()

    def replan(self) -> None:
        self.plan = {kind: tuple((f, (kind, f) in self.windows) for f in fs) for kind, fs in self.routes.items()}

    def eventFilter(self, obj: Any, evt: Any) -> bool:  # noqa: N802
        """Runs for every event in the app: nothing here is called that can be written in (guard.safe's work too)."""
        try:
            if type(evt) not in self.classes:
                return False
            plan = self.plan.get(evt.type())
            if plan is None:
                return False
            window = None
            for handler, only_windows in plan:
                if only_windows:
                    if window is None:
                        window = isinstance(obj, QWidget) and obj.isWindow()
                    if not window:
                        continue
                if handler(obj, evt):
                    return True
            return False
        except Exception:
            guard.report(Dispatcher.eventFilter, "a Qt event")
            return False


# --- taking the others in, and giving them back ---------------------------------------------------------------------


def _known() -> list[tuple[Any, set[str]]]:
    """Kioku's filters that can be taken in, with their types. Asked at every change of screen."""
    found: list[tuple[Any, set[str]]] = []
    taken = _one.taken if _one is not None else []
    if REDRAW in sys.modules and not any(type(obj).__module__ == REDRAW for obj in taken):
        import aqt

        children = aqt.mw.children() if aqt.mw is not None else []
        found += [(c, {"Hide"}) for c in children if (type(c).__module__, type(c).__name__) == (REDRAW, "_Watcher")]
    for module, name, types in KIOKUS:
        obj = getattr(sys.modules.get(module), name, None)
        if obj is not None:
            found.append((obj, types))
    usable = []
    for obj, types in found:
        mentioned = _types_in(type(obj))
        if mentioned is not None and mentioned <= types:
            usable.append((obj, types))
        else:
            logger.info("leaving %s's filter as it is (types %s)", type(obj).__name__, mentioned)
    return usable


def apply() -> None:
    """All of them in one while speed.py's switch is on, else as Kioku and Anki installed them."""
    app = QApplication.instance()
    if app is None:
        return
    if on("speed"):
        _take_in(app)
    else:
        _give_back(app)


def _take_in(app: Any) -> None:
    global _one, _cursor_off
    new = [(obj, types) for obj, types in _known() if _one is None or all(obj is not t for t in _one.taken)]
    if new:
        if _one is None:
            _one = Dispatcher(app)
        for obj, types in new:
            app.removeEventFilter(obj)
            _one.add(obj, types)
        app.removeEventFilter(_one)
        app.installEventFilter(_one)
        logger.info(
            "one event filter for %s; only for windows: %s",
            [type(o).__name__ for o in _one.taken],
            sorted(f"{type(f.__self__).__name__} {k.name}" for k, f in _one.windows),  # type: ignore[attr-defined]
        )
    if sys.platform == "ios" and not _cursor_off:
        from aqt import AnkiApp

        if isinstance(app, AnkiApp):  # (its own filter is the cursor's, and a Close shortcut's on a computer)
            app.removeEventFilter(app)
            _cursor_off = True


def _give_back(app: Any) -> None:
    global _one, _cursor_off
    if _cursor_off:
        app.installEventFilter(app)
        _cursor_off = False
    if _one is not None:
        app.removeEventFilter(_one)
        for obj in reversed(_one.taken):  # in the order they were installed: the first is called last
            app.installEventFilter(obj)
        _one.deleteLater()
        _one = None


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.state_did_change.append(lambda *_a: apply())  # (Kioku makes some of them with its first page, or later)
