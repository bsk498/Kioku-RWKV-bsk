"""The app's code out of one file while the app starts, instead of about 800 small ones.

Python looks for each module in several folders, opens its bytecode, reads it and closes it, 800 times before the first
screen. Most of the 10,000 questions that a start asks the file system before Anki runs are for that; with the one file
3,500 are left. That is 4 % of a start here with the files in memory, and a tenth when they have to be read. The build
(tools/ipa/bytecode.py) writes the bytecode of what a start imports into one file, one piece after the other, in about
the order the modules are asked for. `begin` puts a finder for it in front of Python's own for files, so what Python has
built in, and any finder that stands before that one, is asked first as always. A module that isn't in the file loads as
always.

What a module looks like is Python's own doing: the finder says where the module's file is, as Python's would, and the
loader is Python's own for source files (`__file__`, `__spec__`, a package's `__path__`, its data files, the lines of a
traceback). Only the bytes of the .pyc come from here, and Python checks them as it does a .pyc's.

Old code can't get in. The file holds the very .pyc files that the same step of the build has just made and compared
with their sources, and it is only used if its mark is the one in this build's BUILD.json, which is written after it.
The kit's folder, where both are, is made anew by every patch. A file that is missing, cut short, from another build or
for another Python is left alone, with a line in the log, and a piece that turns out to be broken ends its use.

It is for the app's own modules alone. A name is only looked up while the app's folders are still first on Python's
path, as they were in the beginning: Anki puts its add-ons' folder before them just before it loads the first add-on,
and that ends it. A module inside a package is only served to the app's own copy of that package. When the main window
is there it ends in any case, and nothing of it stays in memory: a piece is read when it is asked for.

The start guard is asked first (start.before_anki): in Kioku's safe mode, and while the guard keeps the kit off, Python
loads everything by itself. "All Changes" isn't known this early, and makes no difference to how a module loads.
"""

from __future__ import annotations

import importlib.util
import logging
import marshal
import os
import sys
from importlib.machinery import PathFinder, SourceFileLoader
from typing import Any

from . import assets

logger = logging.getLogger(__name__)

FILE = "code.pack"  # beside BUILD.json (tools/ipa/bytecode.py writes both names)
FORMAT = b"kioku code 1\n"
HEAD = len(FORMAT) + 4 + 64 + 8 + 4  # Python's number for its bytecode, the build's mark, the whole size, the table's


class _State:
    file: Any = None  # open while it is used
    folders: tuple[str, ...] = ()  # the app's folders, as Python's path has them ("": not on it)
    first: tuple[str, ...] = ()  # the path up to the last of them

    def __init__(self) -> None:
        self.table: dict[str, tuple[int, bool, int, int]] = {}  # module: folder, is it a package, where, how long
        self.used = 0


_s = _State()


class NotUsed(Exception):
    """Why this start does without the file."""


# --- the file ---------------------------------------------------------------------------------------------------------


def _mark_of_this_build() -> bytes:
    with open(os.path.join(assets.KIT, "BUILD.json"), "rb") as f:
        return f.read()


def _table(file: Any) -> tuple[list[str], dict[str, tuple[int, bool, int, int]]]:
    """The folders and the table, if the file is this build's and whole."""
    head = file.read(HEAD)
    if len(head) != HEAD or not head.startswith(FORMAT):
        raise NotUsed("it isn't one")
    at = len(FORMAT)
    number, mark, sizes = head[at : at + 4], head[at + 4 : at + 68], head[at + 68 :]
    if number != importlib.util.MAGIC_NUMBER:
        raise NotUsed("it is for another Python")
    if b'"%s"' % mark not in _mark_of_this_build():
        raise NotUsed("it is another build's")
    if os.fstat(file.fileno()).st_size != int.from_bytes(sizes[:8], "big"):
        raise NotUsed("it isn't whole")
    return marshal.loads(file.read(int.from_bytes(sizes[8:], "big")))


def _on_path(folder: str, resolved: dict[str, str]) -> str:
    """This folder of the app, spelled as Python's path has it; "" if it isn't on it."""
    if folder in sys.path:
        return folder
    return resolved.get(os.path.realpath(folder), "")


# --- finding and loading ----------------------------------------------------------------------------------------------


class _Finder:
    """Stays where it is once this has ended, and finds nothing more: Python may be walking the list it is in."""

    @staticmethod
    def find_spec(name: str, path: Any = None, target: Any = None) -> Any:
        s = _s  # (another thread may end it meanwhile)
        found = s.table.get(name)
        if found is None:
            return None
        if tuple(sys.path[: len(s.first)]) != s.first:
            end()  # (add-ons begin to load, or something else wants to be found before the app's own)
            return None
        folder, package, at, size = found
        file = f"{s.folders[folder]}/{name.replace('.', '/')}"
        if path is not None and next(iter(path), None) != file.rpartition("/")[0]:
            return None  # another copy of the package it is in
        file += "/__init__.py" if package else ".py"
        loader = SourceFileLoader(name, file)
        loader.get_code = _from_the_file(loader, s, at, size)  # type: ignore[method-assign]
        return importlib.util.spec_from_file_location(
            name, file, loader=loader, submodule_search_locations=[] if package else None
        )


def _from_the_file(loader: Any, s: _State, at: int, size: int) -> Any:
    """The loader's get_code for one time: Python's own, which gets the .pyc's bytes from here. Then it is Python's."""

    def get_code(name: str) -> Any:
        del loader.get_code
        file = s.file  # (closed once nobody has it any more, so never while it is being read)
        if file is None:
            return loader.get_code(name)
        loader.path_stats = lambda _path: {"mtime": 0, "size": 0}  # (never compared: these .pyc files say so)
        loader.get_data = lambda _path: os.pread(file.fileno(), size, at)
        try:
            code = loader.get_code(name)
            s.used += 1
            return code
        except Exception as e:
            logger.warning("the app's code in one file: %s is broken in it (%s); each from its own now", name, e)
            end()
        finally:
            del loader.path_stats, loader.get_data
        return loader.get_code(name)

    return get_code


def begin() -> None:
    global _s
    _s = _State()
    try:
        _begin()
    except (NotUsed, OSError) as e:
        why = "it isn't there" if isinstance(e, FileNotFoundError) else str(e)
        logger.warning("the app's code in one file isn't used: %s", why)
        end()
    except Exception:
        logger.exception("the app's code in one file isn't used")
        end()


def _begin() -> None:
    _s.file = open(os.path.join(assets.KIT, FILE), "rb", buffering=0)  # noqa: SIM115 (closed with the last use of it)
    names, _s.table = _table(_s.file)
    bundle = os.path.dirname(os.path.dirname(os.path.dirname(assets.KIT)))
    folders = [os.path.join(bundle, *name.split("/")) for name in names]
    resolved = {} if set(folders) <= set(sys.path) else {os.path.realpath(p): p for p in reversed(sys.path) if p}
    _s.folders = tuple(_on_path(folder, resolved) for folder in folders)
    if not all(_s.folders):
        raise NotUsed("not all of the app's folders are on Python's path")
    _s.first = tuple(sys.path[: max(map(sys.path.index, _s.folders)) + 1])
    if _Finder not in sys.meta_path:
        sys.meta_path.insert(sys.meta_path.index(PathFinder), _Finder)


def end() -> None:
    """Python's own way again."""
    global _s
    done, _s = _s, _State()
    done.file = None
    if done.used:
        logger.info("the app's code in one file: %d of its %d modules used", done.used, len(done.table))


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(end)
