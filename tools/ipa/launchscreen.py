"""Kioku's launch screen in black: what iOS shows from the tap on the icon until the app draws.

It is a compiled storyboard, the same for every start: iOS reads it before any of the app runs, so no setting can reach
it. Kioku's is an empty view in the system's background colour, white on a light phone, and the kit's own opening screen
(custom/system/opening.py, dark unless it is switched) would begin with a flash.

The view's file is a "NIBArchive": a list of objects, of the names of their values, and of the values. Its one colour is
the system's by a name (UISystemColorName), with a plain white beside it for a system that doesn't know the name. Here
the name's key becomes one that nothing asks for, and the white beside it a black: a plain colour, as Xcode writes one.
Every byte keeps its place. A file that isn't built like that stays as it is, and the report says so.
"""

from __future__ import annotations

import glob
import os
import struct

from . import infoplist

MARK = b"NIBArchive"
SYSTEM, UNUSED = b"UISystemColorName", b"KCSystemColorName"
FLOAT, DATA = 6, 8
SIZES = {0: 1, 1: 2, 2: 4, 3: 8, 4: 0, 5: 0, FLOAT: 4, 7: 8, 9: 0, 10: 4}  # a value's bytes, by its type


def _varint(b: bytes, at: int) -> tuple[int, int]:
    """(a number of 7 bits a byte, the last one marked; where it ends)."""
    number = shift = 0
    while True:
        byte = b[at]
        at += 1
        number |= (byte & 0x7F) << shift
        shift += 7
        if byte & 0x80:
            return number, at


def _values(b: bytes) -> dict[bytes, list[tuple[int, int, int]]]:
    """The archive's values by name: (type, where its bytes start, how many)."""
    keys_n, keys_at, values_n, values_at, classes_at = (
        struct.unpack_from("<10i", b, len(MARK))[i] for i in (4, 5, 6, 7, 9)
    )
    at, names = keys_at, []
    for _ in range(keys_n):
        size, at = _varint(b, at)
        names.append(b[at : at + size])
        at += size
    if at != values_at:
        raise ValueError("the names don't end where the values start")
    found: dict[bytes, list[tuple[int, int, int]]] = {}
    for _ in range(values_n):
        name, at = _varint(b, at)
        kind = b[at]
        at += 1
        if kind == DATA:
            size, at = _varint(b, at)
        else:
            size = SIZES[kind]
        found.setdefault(names[name], []).append((kind, at, size))
        at += size
    if at != classes_at:
        raise ValueError("the values don't end where the classes start")
    return found


def black(b: bytes) -> bytes | None:
    """The file with its one background black; None: it isn't built as described above."""
    if not b.startswith(MARK):
        return None
    try:
        found = _values(b)
    except (IndexError, KeyError, ValueError, struct.error):
        return None
    white = found.get(b"UIWhite", [])
    text = found.get(b"NSWhite", [])
    named = len(found.get(SYSTEM, [])) or len(found.get(UNUSED, []))
    if len(found.get(b"UIBackgroundColor", [])) != 1 or named != 1 or len(white) != 1 or len(text) != 1:
        return None
    if white[0][0] != FLOAT or text[0][0] != DATA or text[0][2] != 1:
        return None
    if b.count(SYSTEM) != 1 and b.count(UNUSED) != 1:
        return None
    out = bytearray(b.replace(SYSTEM, UNUSED))
    out[white[0][1] : white[0][1] + 4] = struct.pack("<f", 0.0)
    out[text[0][1] : text[0][1] + 1] = b"0"
    return bytes(out)


def make_dark(app: str) -> str:
    """The launch screen black, and the clock on it white. Idempotent."""
    name = infoplist.launch_storyboard(app)
    views = glob.glob(os.path.join(glob.escape(app), name + ".storyboardc", "*-view-*.nib")) if name else []
    changed = None
    if len(views) == 1:
        with open(views[0], "rb") as f:
            changed = black(f.read())
    if changed is None:
        return "launch screen: Kioku's own (it isn't built as the kit knows it)"
    with open(views[0], "wb") as f:
        f.write(changed)
    infoplist.white_clock(app)
    return "launch screen black"
