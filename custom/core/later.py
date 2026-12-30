"""What the first screen doesn't need, left until something asks for it.

Most of a start is Python running the files of about 1,000 modules, before even the opening picture can show, and they
stay in memory. Some of them serve only windows that may never be opened. Anki's files are left as they are: what a few
of them import at their top and want only much later is stood in for (`Later`), and the real one comes the first time
it is used.

- bs4, which Anki's editor cleans pasted HTML with (its patterns take longer to prepare than any other module's).
- asyncio, for the few requests of Anki's newer pages that wait for an answer (a file picked, a question).
- markdown, for the text of error boxes and add-ons' help.
- jinja2, flask's language for templates: Anki's web server sends files and answers posts, and draws none.
- aqt.forms, a package that does nothing but import the layouts of Anki's forty windows: each comes with its window.

Together 167 modules, a fifth of the start's processor time and 4.6 MB (offscreen). Only the files in `WAITING` get a
stand-in, from their own import lines, and `sys.modules` never holds one: whoever else imports the library has the real
one, loaded once, under Python's own lock, whichever thread is first. It is the app's even when an add-on brings a copy
and puts its folder first on the path, as it is when Anki loads it before any add-on (`_places`). A module that can't
load with its stand-ins is loaded once more with the real libraries.

Python's automatic clean-up of memory is off as well while all this loads: nothing that loads is garbage, and it would
be walked some 60 times on the way (gcquiet.py does the rest).

`begin` runs before anything of Anki is imported and after the start guard was asked (start.before_anki), so a start
this breaks is counted, and the third is Kioku's own. `when_imported` is for the kit's own patches: run when Anki loads
the module, so that none is loaded only to be patched.
"""

from __future__ import annotations

import builtins
import gc
import importlib
import importlib.util
import logging
import re
import sys
from collections.abc import Callable
from importlib.machinery import PathFinder
from typing import Any

logger = logging.getLogger(__name__)

# Anki's files, and what they import at their top and use much later, if at all
WAITING: dict[str, tuple[str, ...]] = {
    "aqt.editor_legacy": ("bs4",),
    "aqt.mediasrv": ("asyncio",),
    "aqt.addons": ("markdown", "markdown.extensions"),
    "anki._backend": ("markdown",),
    "aqt.errors": ("markdown",),
    "aqt.sound": ("markdown",),
    "aqt.url_schemes": ("markdown",),
    "aqt.browser.browser": ("markdown",),
    "aqt.browser.find_and_replace": ("markdown",),
    "flask": ("jinja2", "flask.templating"),
    "flask.app": ("jinja2", "flask.templating"),
    "flask.sansio.app": ("jinja2", "flask.templating"),
    "flask.sansio.scaffold": ("jinja2", "flask.templating"),
}
FORMS = "aqt.forms"
# all that aqt/forms/__init__.py is: comments and one import of its modules
_ONLY_IMPORTS = re.compile(r"(?:\s|#[^\n]*\n)*from \. import \(((?:\s*\w+,)*(?:\s*\w+)?)\s*\)\s*")

# module: what goes around its loading; called with the module and its own loader's exec_module
_around: dict[str, Callable[[Any, Callable[[Any], None]], None]] = {}
_places: dict[str, list[str]] = {}  # library: where Python looked for it before there were add-ons


class Later:
    """Stands for a library, or for something in one, until it is used; then the real one is asked.

    A class out of the library works as well: called, in `isinstance`, or built on, it is the real one."""

    def __init__(self, library: str, name: str = "", names: tuple[str, ...] = ()) -> None:
        self._kc_library = library
        self._kc_name = name
        for n in names:  # (`from library import n`)
            setattr(self, n, Later(library, n))

    def _kc_real(self) -> Any:
        module = importlib.import_module(self._kc_library)
        if not self._kc_name:
            return module
        if not hasattr(module, self._kc_name):  # (a file of the library's, as `from x import y` finds it)
            importlib.import_module(f"{self._kc_library}.{self._kc_name}")
        return getattr(module, self._kc_name)

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__"):  # (Python's own questions: `__path__`, `__wrapped__`)
            raise AttributeError(name)
        return getattr(self._kc_real(), name)

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return self._kc_real()(*args, **kwargs)

    def __instancecheck__(self, it: Any) -> bool:
        return isinstance(it, self._kc_real())

    def __mro_entries__(self, _bases: Any) -> tuple[Any, ...]:
        return (self._kc_real(),)

    def __repr__(self) -> str:
        return f"<{self._kc_library} {self._kc_name or 'library'}, loaded when it is used>"


def _with_stand_ins(libraries: tuple[str, ...]) -> Callable[[Any, Callable[[Any], None]], None]:
    def load(module: Any, run: Callable[[Any], None]) -> None:
        plain = builtins.__import__

        def imports(name: str, globals: Any = None, locals: Any = None, fromlist: Any = (), level: int = 0) -> Any:
            if globals is module.__dict__:
                whole = importlib.util.resolve_name("." * level + name, module.__package__) if level else name
                if whole in libraries and whole not in sys.modules:
                    return Later(whole, names=fromlist or ())
            return plain(name, globals, locals, fromlist, level)

        builtins.__import__ = imports
        try:
            run(module)
            for whole in libraries:  # (a file of its own: importing it would have left its name here)
                package, _, name = whole.rpartition(".")
                if package == module.__name__ and whole not in sys.modules:
                    module.__dict__.setdefault(name, Later(whole))
            return
        except Exception:
            logger.exception("%s: loaded once more, without stand-ins", module.__name__)
        finally:
            builtins.__import__ = plain
        run(module)

    return load


def _forms(module: Any, run: Callable[[Any], None]) -> None:
    """aqt.forms: each window's layout is imported when it is first asked for."""
    try:
        found = _ONLY_IMPORTS.fullmatch(module.__spec__.loader.get_source(FORMS))
    except Exception:
        found = None
    if found is None:  # it does more now
        run(module)
        return
    names = set(found[1].replace(",", " ").split())

    def get(name: str) -> Any:
        if name in names:
            return importlib.import_module(f"{FORMS}.{name}")
        raise AttributeError(f"module {FORMS!r} has no attribute {name!r}")

    module.__getattr__ = get
    module.__dir__ = lambda: sorted({*vars(module), *names})
    module.__all__ = sorted(names)  # (`from aqt.forms import *`)


class _Finder:
    """Finds a module as Python does, and puts what is in `_around` around its loading. Others it leaves alone."""

    def find_spec(self, name: str, path: Any = None, target: Any = None) -> Any:
        if name not in _around:
            return None
        if name in _places:
            spec = PathFinder.find_spec(name, _places[name])
        else:
            others = (
                f.find_spec(name, path, target) for f in sys.meta_path if f is not self and hasattr(f, "find_spec")
            )
            spec = next((s for s in others if s is not None), None)
        run = getattr(getattr(spec, "loader", None), "exec_module", None)
        if run is not None:

            def exec_module(module: Any) -> None:
                del spec.loader.exec_module  # (its own again)
                around = _around.pop(name, None)
                around(module, run) if around is not None else run(module)

            spec.loader.exec_module = exec_module
        return spec


def _watch(name: str, around: Callable[[Any, Callable[[Any], None]], None]) -> None:
    if not any(isinstance(f, _Finder) for f in sys.meta_path):
        sys.meta_path.insert(0, _Finder())
    _around[name] = around


def _own_copy(library: str) -> None:
    """The first time a library is imported, by anyone, it is the app's."""

    def load(module: Any, run: Callable[[Any], None]) -> None:
        _places.pop(library, None)
        run(module)

    _places[library] = list(sys.path)
    _watch(library, load)


def begin() -> None:
    gc.disable()  # (Anki's own start does it for good: AnkiQt.disable_automatic_garbage_collection)
    for name, libraries in WAITING.items():
        _watch(name, _with_stand_ins(libraries))
        _own_copy(libraries[0])
    _watch(FORMS, _forms)


def when_imported(name: str, feature: str, fn: Callable[[], None]) -> None:
    """Run fn as soon as Anki has loaded the module `name`, before the code that imports it goes on (so before that
    copies a name out of it); at once if it is loaded. A failure is reported as at the start (start.run)."""
    from . import start

    if name in sys.modules:
        start.run(feature, fn)
        return
    earlier = _around.get(name)

    def load(module: Any, run: Callable[[Any], None]) -> None:
        earlier(module, run) if earlier is not None else run(module)
        start.run(feature, fn)

    _watch(name, load)
