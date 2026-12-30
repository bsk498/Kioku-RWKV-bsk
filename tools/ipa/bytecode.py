"""Python bytecode for the whole app, made when it is built."""

from __future__ import annotations

import compileall
import glob
import os
import py_compile
import shutil
import subprocess
import sys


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
