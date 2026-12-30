"""The kit's own folder: its version, whether Python can read it, and the add-on that goes with it."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil

ADDON = "rt_rwkv"


def version(custom: str) -> str:
    with open(os.path.join(custom, "__init__.py"), encoding="utf-8") as f:
        found = re.search(r'^VERSION = "([^"]*)"', f.read(), re.M)
    return found.group(1) if found else "?"


def number(custom: str) -> int:
    """-42 from VERSION = "2026.12.14-42" in the kit's __init__.py."""
    digits = version(custom).rpartition("-")[2]
    return int(digits) if digits.isdigit() else 0


def syntax(folder: str) -> list[str]:
    """The Python files under folder that Python can't read."""
    bad = []
    for where, _dirs, names in sorted(os.walk(folder)):
        for name in sorted(names):
            if not name.endswith(".py") or name.startswith("._"):  # (macOS's AppleDouble files)
                continue
            path = os.path.join(where, name)
            try:
                with open(path, encoding="utf-8") as f:
                    compile(f.read(), path, "exec")
            except (SyntaxError, ValueError) as e:  # ValueError: not UTF-8, or a NUL byte
                bad.append(f"{os.path.relpath(path, folder)}: {e}")
    return bad


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def add_addon(custom: str, src: str) -> str:
    """The Remaining Time add-on into the kit (custom/addons), from src if that has it. On the phone system/builtin.py
    copies it to where add-ons are, when the one there is older: by the manifest's number, or with the same number
    by "build", made of its files here (a change with the number left as it was still gets there)."""
    folder = os.path.join(custom, "addons", ADDON)
    if os.path.isfile(os.path.join(src, "manifest.json")):
        bad = syntax(src)
        if bad:
            raise SystemExit("error: syntax errors in the Remaining Time add-on:\n  " + "\n  ".join(bad))
        shutil.rmtree(folder, ignore_errors=True)
        shutil.copytree(
            src,
            folder,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "meta.json", "user_files", ".DS_Store", "._*"),
        )
    manifest = os.path.join(folder, "manifest.json")
    if not os.path.isfile(manifest):
        return "no Remaining Time add-on (addons/rt_rwkv)"
    with open(manifest, encoding="utf-8") as f:
        info = json.load(f)
    h = hashlib.sha256()
    for path in sorted(os.path.join(d, n) for d, _s, names in os.walk(folder) for n in names if n != "manifest.json"):
        h.update(os.path.relpath(path, folder).replace(os.sep, "/").encode() + b"\0" + sha256(path).encode())
    info["build"] = h.hexdigest()[:16]
    with open(manifest, "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2)
    return f"Remaining Time {info['mod']}"
