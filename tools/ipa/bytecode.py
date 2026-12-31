"""Python bytecode for the whole app, made when it is built: a file for each module, as Python looks for them, and the
ones a start needs once more in one file (custom/core/onefile.py, which reads it and says what it is for)."""

from __future__ import annotations

import ast
import compileall
import glob
import hashlib
import importlib.machinery
import importlib.util
import json
import marshal
import os
import py_compile
import re
import shutil
import subprocess
import sys
from collections.abc import Iterator
from typing import Any

ONE_FILE = "code.pack"  # in the kit's folder; these two as in custom/core/onefile.py
FORMAT = b"kioku code 1\n"
MARK = "code"  # in BUILD.json


def app_python(app: str) -> str:
    """The Python the app carries ("3.13")."""
    found = glob.glob(os.path.join(app, "python", "lib", "python3.*"))
    return os.path.basename(found[0])[len("python") :] if found else ""


def _compile_roots(app: str) -> list[str]:
    roots = [os.path.join(app, sub) for sub in ("app", "app_packages", os.path.join("python", "lib"))]
    return [r for r in roots if os.path.isdir(r)]


def _pyc_times(roots: list[str]) -> dict[str, int]:
    return {
        path: os.stat(path).st_mtime_ns
        for r in roots
        for path in glob.glob(os.path.join(r, "**", "__pycache__", "*.pyc"), recursive=True)
    }


def _made(before: dict[str, int], roots: list[str]) -> int:
    """The .pyc files written since `before`."""
    return sum(1 for path, when in _pyc_times(roots).items() if before.get(path) != when)


def precompile(app: str) -> str:
    """Bytecode for every .py in the app (Kioku, the kit, Anki, the RWKV fork, the standard library). The app bundle is
    read-only on the phone, so Python can't keep the bytecode it compiles: without these it recompiles every module it
    imports (about 15 MB of source) at every cold start. Hash-based and unchecked, so the files' dates on the phone
    don't matter; made only with the app's Python version (another version's bytecode would be ignored): this Python, or
    python3.X from the PATH."""
    want = app_python(app)
    have = f"{sys.version_info[0]}.{sys.version_info[1]}"
    roots = _compile_roots(app)
    before = _pyc_times(roots)
    if want == have:
        for root in roots:
            compileall.compile_dir(
                root,
                quiet=2,
                workers=0,
                invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH,
            )
        return f"bytecode for {_made(before, roots)} modules (Python {have})"
    other = shutil.which(f"python{want}") if want else None
    if not other:
        return f"bytecode skipped (the app's Python is {want or '?'}, this is {have}; no python{want} on the PATH)"
    for root in roots:
        subprocess.run(
            [other, "-m", "compileall", "-q", "-j", "0", "--invalidation-mode", "unchecked-hash", root],
            check=False,
            stdout=subprocess.DEVNULL,
        )
    return f"bytecode for {_made(before, roots)} modules (Python {want}, {other})"


# --- what a start imports, in one file --------------------------------------------------------------------------------

NATIVE = (".so", ".fwork", ".pyd", ".dylib")
NOT_AT_A_START = re.compile(r"TYPE_CHECKING|__name__ ==|win32")  # what stands under an `if` like this
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)


class _App:
    """The app's modules, as Python will find them on the phone."""

    def __init__(self, app: str) -> None:
        self.app = app
        self.folders = [f"python/lib/python{app_python(app)}", "app", "app_packages"]
        self._listed: dict[str, frozenset[str]] = {}
        self._found: dict[str, tuple[int, str] | None] = {}

    def _list(self, folder: str) -> frozenset[str]:
        if folder not in self._listed:
            path = os.path.join(self.app, folder)
            self._listed[folder] = frozenset(os.listdir(path) if os.path.isdir(path) else ())
        return self._listed[folder]

    def _in(self, folder: str, name: str) -> str:
        """The module's file in this folder, "" if there is none, "-" if it is there and not just a source file."""
        up, _, last = f"{folder}/{name.replace('.', '/')}".rpartition("/")
        there = self._list(up)
        if last in there and "__init__.py" in self._list(f"{up}/{last}"):
            return f"{up}/{last}/__init__.py"
        if any(n.startswith(last + ".") and n.endswith(NATIVE) for n in there):
            return "-"
        return f"{up}/{last}.py" if f"{last}.py" in there else ""

    def find(self, name: str) -> tuple[int, str] | None:
        """Which of the folders, and the file in it. None also for a name that more than one folder has: which is meant
        is for Python to say."""
        if name not in self._found:
            top = name.partition(".")[0]
            has = [i for i, folder in enumerate(self.folders) if self._in(folder, top) or top in self._list(folder)]
            file = self._in(self.folders[has[0]], name) if len(has) == 1 else ""
            if any(n.startswith(top + ".") for n in self._list(f"{self.folders[0]}/lib-dynload")):
                file = ""
            self._found[name] = (has[0], file) if file.endswith(".py") else None
        return self._found[name]


def _imports(tree: ast.AST, inside: bool) -> Iterator[ast.Import | ast.ImportFrom]:
    """The import lines that run as the module loads, in their order; inside: those in its functions too. Not what is
    for typing, for Windows, or for when a better one is missing."""
    todo = list(ast.iter_child_nodes(tree))[::-1]
    while todo:
        n = todo.pop()
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            yield n
        elif isinstance(n, ast.If) and NOT_AT_A_START.search(ast.unparse(n.test)):
            todo += n.orelse[::-1]
        elif isinstance(n, ast.ExceptHandler) and n.type is not None and "ImportError" in ast.unparse(n.type):
            continue
        elif not isinstance(n, ast.expr) and (inside or not isinstance(n, FUNCTIONS)):
            todo += list(ast.iter_child_nodes(n))[::-1]


def _names(line: ast.Import | ast.ImportFrom, package: str) -> Iterator[str]:
    """What an import line can load: each module with the packages it is in. (`from x import y`: y may be one.)"""
    if isinstance(line, ast.Import):
        names = [a.name for a in line.names]
    else:
        parts = package.split(".")[: package.count(".") + 2 - line.level] if line.level else []
        base = ".".join([*parts, *([line.module] if line.module else [])])
        names = [base, *(f"{base}.{a.name}" for a in line.names)]
    for name in names:
        parts = name.split(".")
        for i in range(1, len(parts) + 1):
            yield ".".join(parts[:i])


def _constant(path: str, name: str, empty: Any) -> Any:
    """A constant out of one of the kit's files, without running it."""
    try:
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
    except OSError:
        return empty
    for n in tree.body:
        if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None:
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            if any(isinstance(t, ast.Name) and t.id == name for t in targets):
                return ast.literal_eval(n.value)
    return empty


def start_modules(app: str, kit: str) -> dict[str, tuple[int, str]]:
    """The modules a start loads, in about that order: what Kioku's first module, the kit's features and Anki's main
    window import, and what those do. Read from the sources, so it follows any update by itself. One too many costs some
    room, one too few loads from its own file."""
    core = os.path.join(kit, "core")
    features = _constant(os.path.join(core, "start.py"), "FEATURES", ())
    waiting = _constant(os.path.join(core, "later.py"), "WAITING", {})
    later = {library for libraries in waiting.values() for library in libraries}
    kioku = "kioku.custom"
    modules = _App(app)
    found: dict[str, tuple[int, str]] = {}
    seen: set[str] = set()

    def wanted(name: str) -> bool:
        if name in seen:
            return False
        seen.add(name)
        if any(name == library or name.startswith(library + ".") for library in later):
            return False
        return importlib.machinery.FrozenImporter.find_spec(name) is None  # (Python has those in itself)

    todo = [iter(["kioku.__main__", *(f"{kioku}.{name}" for name in features), "aqt", "aqt.main"])]
    while todo:
        name = next(todo[-1], None)
        if name is None:
            todo.pop()
            continue
        where = modules.find(name) if wanted(name) else None
        if where is None:
            continue
        if not name.endswith(".__main__"):
            found[name] = where
        with open(os.path.join(app, where[1]), "rb") as f:
            try:
                tree = ast.parse(f.read())
            except (SyntaxError, ValueError):
                continue
        # Kioku's own files and Anki's main window import much of what they need as they start, inside their functions
        inside = name in ("aqt", "aqt.main") or (name.startswith("kioku.") and not name.startswith(kioku))
        package = name if where[1].endswith("/__init__.py") else name.rpartition(".")[0]
        todo.append(iter([n for line in _imports(tree, inside) for n in _names(line, package)]))
    return found


def _bytecode_of(path: str) -> bytes | None:
    """The module's .pyc, if it is of this very source and such that Python doesn't compare the two on the phone."""
    try:
        with open(path, "rb") as f, open(importlib.util.cache_from_source(path), "rb") as made:
            source, code = f.read(), made.read()
    except OSError:
        return None
    unchecked = (1).to_bytes(4, "little")
    ours = importlib.util.MAGIC_NUMBER + unchecked + importlib.util.source_hash(source)
    return code if code.startswith(ours) and len(code) > len(ours) else None


def _write_one_file(app: str, kit: str) -> dict[str, Any]:
    """By the app's Python version, right after precompile."""
    table: dict[str, tuple[int, bool, int, int]] = {}
    pieces: list[bytes] = []
    at = 0
    for name, (folder, file) in start_modules(app, kit).items():
        code = _bytecode_of(os.path.join(app, file))
        if code is not None:
            table[name] = (folder, file.endswith("/__init__.py"), at, len(code))
            pieces.append(code)
            at += len(code)

    def index(start: int) -> bytes:
        whole = {name: (folder, package, start + at, size) for name, (folder, package, at, size) in table.items()}
        return marshal.dumps((_App(app).folders, whole), 2)

    head = len(FORMAT) + 4 + 64 + 8 + 4
    room = len(index(1 << 30))  # (numbers take the same room whatever they are, below 2 GB)
    listed = index(head + room)
    if len(listed) != room or not table:
        raise ValueError("no modules" if not table else "the table's size")
    mark = hashlib.sha256(b"".join([importlib.util.MAGIC_NUMBER, listed, *pieces])).hexdigest()
    total = head + room + at
    with open(os.path.join(kit, ONE_FILE), "wb") as f:
        f.write(
            FORMAT + importlib.util.MAGIC_NUMBER + mark.encode() + total.to_bytes(8, "big") + room.to_bytes(4, "big")
        )
        f.write(listed)
        f.writelines(pieces)
    return {MARK: mark, "modules": len(table), "size": total}


def one_file(app: str, kit: str) -> dict[str, Any]:
    """The bytecode of what a start imports in one file in the kit's folder: {"code": its mark, for BUILD.json, "text":
    what to say about it}. To be called right after precompile, when nothing changes a source any more. Without it (no
    Python of the app's version here, or a surprise) the app loads its modules one by one."""
    path = os.path.join(kit, ONE_FILE)
    if os.path.exists(path):
        os.remove(path)
    want = app_python(app)
    try:
        if want == f"{sys.version_info[0]}.{sys.version_info[1]}":
            made = _write_one_file(app, kit)
        else:
            other = shutil.which(f"python{want}") if want else None
            if not other:
                return {MARK: "", "text": ""}
            run = subprocess.run(
                [other, os.path.abspath(__file__), app, kit], capture_output=True, text=True, check=True
            )
            made = json.loads(run.stdout)
    except Exception as e:
        if os.path.exists(path):
            os.remove(path)
        said = getattr(e, "stderr", "") or str(e)
        return {MARK: "", "text": f", not in one file ({said.strip().splitlines()[-1] if said.strip() else type(e)})"}
    return {MARK: made[MARK], "text": f", {made['modules']} of them also in one file ({made['size'] / 1e6:.1f} MB)"}


if __name__ == "__main__":  # (one_file runs it with the app's Python)
    print(json.dumps(_write_one_file(*sys.argv[1:3])))
