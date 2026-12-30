"""An IPA (a zip) as a folder and back, with modes, dates and symlinks.

What the kit leaves alone keeps its compressed bytes: packing 350 MB anew was most of a build's time.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import stat
import struct
import sys
import time
import zipfile
import zlib
from collections.abc import Callable
from typing import BinaryIO


def app_dir(root: str) -> str:
    """The one app in an unpacked IPA."""
    payload = os.path.join(root, "Payload")
    apps = [d for d in os.listdir(payload) if d.endswith(".app")] if os.path.isdir(payload) else []
    if len(apps) != 1:
        sys.exit(f"error: expected one Payload/*.app in the IPA, found {len(apps)}: not a Kioku IPA")
    return os.path.join(payload, apps[0])


def _open_ipa(ipa: str) -> zipfile.ZipFile:
    try:
        return zipfile.ZipFile(ipa)
    except FileNotFoundError:
        sys.exit(f"error: {ipa}: no such file")
    except zipfile.BadZipFile as e:
        sys.exit(f"error: {ipa} isn't a whole IPA ({e}): download it again")


def _zip_time(date_time: tuple) -> float | None:
    """A zip entry's date (local time, as zip tools write it) as a file time."""
    try:
        return time.mktime(tuple(date_time) + (0, 0, -1))
    except (OverflowError, ValueError):
        return None


def extract(ipa: str, dest: str, wanted: Callable[[str], bool] | None = None) -> None:
    """The IPA's files into dest with their modes and dates (so that pack() can tell the ones the kit left alone),
    symlinks and empty folders; only the members `wanted` accepts, if given. kioku_update.py builds what it downloads,
    so a member that would land outside dest (an absolute name or "..") or a symlink that points out of it stops the
    build, and symlinks are made last, so that nothing is written through one (Kioku's IPA has none)."""
    links = []
    with _open_ipa(ipa) as z:
        for info in z.infolist():
            name = info.filename
            if wanted is not None and not wanted(name):
                continue
            parts = name.replace("\\", "/").split("/")
            if name.startswith(("/", "\\")) or ".." in parts or ":" in parts[0]:
                sys.exit(f"error: {ipa}: a file outside the app ({name!r}): not a Kioku IPA")
            path = os.path.join(dest, *[p for p in parts if p])
            mode = info.external_attr >> 16
            if info.is_dir():
                os.makedirs(path, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if stat.S_ISLNK(mode):
                links.append((z.read(info).decode(), path))
                continue
            with z.open(info) as src, open(path, "wb") as out:
                shutil.copyfileobj(src, out, 1 << 20)
            if mode & 0o777:
                os.chmod(path, mode & 0o777)
            when = _zip_time(info.date_time)
            if when is not None:
                os.utime(path, (when, when))
    # each in a real folder made above (a symlink named like one stops the build)
    for target, path in links:
        if os.path.isdir(path) and not os.path.islink(path):
            sys.exit(f"error: {ipa}: {os.path.relpath(path, dest)} is both a folder and a symlink")
        if os.path.lexists(path):
            os.remove(path)
        os.symlink(target, path)
    root = os.path.realpath(dest)
    for target, path in links:  # all made, so a chain of them is followed to its end
        lands = os.path.realpath(path)
        if lands != root and not lands.startswith(root + os.sep):
            sys.exit(
                f"error: {ipa}: a symlink out of the app ({os.path.relpath(path, dest)} -> {target}): not a Kioku IPA"
            )


_RAW_ATTRS = ("fp", "start_dir", "filelist", "NameToInfo", "_lock", "_writing", "_writecheck", "_didModify")


def _write_raw(z: zipfile.ZipFile, zinfo: zipfile.ZipInfo, src: BinaryIO, old: zipfile.ZipInfo) -> bool:
    """Writes old's compressed bytes (read from src, the IPA they came from) as zinfo, as they are. zipfile has no
    public way to do it; these are the steps of its own writestr() (the same from Python 3.6 to 3.14). False, with
    nothing written, if zipfile ever changes them: the file is then compressed again."""
    if not all(hasattr(z, a) for a in _RAW_ATTRS) or z._writing or old.flag_bits & 0x1:
        return False
    src.seek(old.header_offset)
    head = src.read(30)
    if len(head) != 30 or head[:4] != b"PK\x03\x04":
        return False
    name_len, extra_len = struct.unpack("<HH", head[26:30])
    src.seek(old.header_offset + 30 + name_len + extra_len)
    zinfo.compress_type = old.compress_type
    zinfo.flag_bits = old.flag_bits & 0x06  # deflate's level hint; sizes in the header, not after
    zinfo.CRC, zinfo.compress_size, zinfo.file_size = old.CRC, old.compress_size, old.file_size
    with z._lock:
        z.fp.seek(z.start_dir)
        zinfo.header_offset = z.fp.tell()
        z._writecheck(zinfo)
        z._didModify = True
        z.fp.write(zinfo.FileHeader())
        left = old.compress_size
        while left:
            block = src.read(min(left, 1 << 20))
            if not block:
                raise OSError(f"{old.filename}: the IPA ends early")
            z.fp.write(block)
            left -= len(block)
        z.start_dir = z.fp.tell()
        z.filelist.append(zinfo)
        z.NameToInfo[zinfo.filename] = zinfo
    return True


def _copy_raw(z: zipfile.ZipFile, path: str, arc: str, raw: BinaryIO, was: zipfile.ZipInfo) -> bool:
    info = zipfile.ZipInfo.from_file(path, arc, strict_timestamps=False)
    info.date_time = was.date_time
    return _write_raw(z, info, raw, was)


def _crc(path: str) -> int:
    crc = 0
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            crc = zlib.crc32(block, crc)
    return crc


def _unchanged(path: str, was: zipfile.ZipInfo | None) -> bool:
    """Whether the file is still what extract() made of the entry: its size, date and CRC."""
    if was is None or was.is_dir() or was.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
        return False
    st = os.stat(path)
    return was.file_size == st.st_size and st.st_mtime == _zip_time(was.date_time) and _crc(path) == was.CRC


def pack(src: str, ipa: str, reuse: str | None = None) -> dict[str, int]:
    """src as an IPA: in sorted order, folders as entries (empty ones exist in Kioku's bundle), symlinks as symlinks,
    file modes kept. A file still as extract() took it out of `reuse` (all but what the kit adds or changes) gets that
    entry's compressed bytes and date. Written beside ipa and renamed when complete, so a build that stops never leaves
    half an IPA under the name. Returns how many files were copied and how many compressed."""
    counts = {"copied": 0, "compressed": 0}
    part = ipa + ".part"
    with contextlib.ExitStack() as opened:
        opened.callback(lambda: os.path.exists(part) and os.remove(part))
        old: dict[str, zipfile.ZipInfo] = {}
        raw = None
        if reuse:
            old = {i.filename: i for i in opened.enter_context(_open_ipa(reuse)).infolist()}
            raw = opened.enter_context(open(reuse, "rb"))
        # strict_timestamps off: extract() gives files their entry's date, and an entry dated 0 (month and day 0, which
        # some zip tools write) is 30 Nov 1979 as a file date, which zipfile refuses. Such a file is copied with its
        # entry's own date, or written dated 1 Jan 1980.
        with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED, compresslevel=6, strict_timestamps=False) as z:
            for root, dirs, files in os.walk(src):
                dirs[:] = sorted(d for d in dirs if d != ".git")
                for name in dirs + sorted(files):
                    path = os.path.join(root, name)
                    arc = os.path.relpath(path, src).replace(os.sep, "/")
                    if os.path.islink(path):
                        info = zipfile.ZipInfo(arc)
                        info.external_attr = (stat.S_IFLNK | 0o777) << 16
                        z.writestr(info, os.readlink(path))
                    elif os.path.isdir(path):
                        was = old.get(arc + "/")
                        info = zipfile.ZipInfo(arc + "/", was.date_time if was else (1980, 1, 1, 0, 0, 0))
                        info.external_attr = (stat.S_IFDIR | 0o755) << 16 | 0x10
                        z.writestr(info, b"")
                    elif name == ".DS_Store" or name.startswith("._"):
                        continue  # Finder's and AppleDouble files
                    elif _unchanged(path, old.get(arc)) and _copy_raw(z, path, arc, raw, old[arc]):
                        counts["copied"] += 1
                    else:
                        z.write(path, arc)
                        counts["compressed"] += 1
        os.replace(part, ipa)
    return counts
