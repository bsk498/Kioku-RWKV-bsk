"""-70 independent review, the start and the build: safestart, compat, guard, recover,
custom/__init__.py, patch_ipa.py, tools/kioku_update.py, .github/workflows/build.yml.

-70, a review of every part of the app's code. These files decide
whether Kioku starts at all on the phone and whether a build is safe to install. What
was wrong, each checked here:

- safestart.key(): an IPA built from new code before VERSION is raised had the key of
  the build already proven on the phone (an IPA built from kit-70 today:
  19.69.0|98489228|2026.12.20-69, the -69 IPA's), so a start it crashed was never
  counted and the guard could not switch the kit off. The key now has BUILD.json's
  "built" too: every IPA is a new build to the guard; the same IPA (SideStore's weekly
  re-signing) stays proven.
- archive.pack(): since -70 kept the files' dates, an entry dated 0 (month and day
  0, as some zip tools write) became a 1979 file date and the build stopped with
  "ZIP does not support timestamps before 1980" (-69 built it).
- bytecode.precompile(): "bytecode for N modules" counted only the files that were
  new: patching an IPA patched before said 58 (or 0) while all 2,081 were made again.
- patch_ipa.py CHECKS: the five windows ankiwindows.py knows by class name (Custom
  Study, Study Deck, Note Types, Fields, Browse) were checked on the phone (compat) but
  not when an IPA is built, so a build that renamed one was published, not held back.
- compat.py and custom/__init__.py named tools/patch_ipa.py (it is at the top level).

And the IPA writer, checked against Kioku's own IPAs (nothing wrong found): each built
IPA is read record by record (not through zipfile): local headers agree with the
central directory, entries follow one another without gaps or overlaps, every deflate
stream ends where it should and its CRC holds, "made by" Unix, no zip64; against the
IPA it came from: no entry lost, every entry's mode and type kept, unchanged files'
dates kept, the main binary the same bytes with 0755, every Mach-O file executable.
An upstream IPA written by a streaming tool (data descriptors, Info-ZIP extra fields)
is copied correctly; a pack that stops in the middle of copying leaves no IPA.

Needs nothing but this folder; the real builds use KIOKU_IPA (see
paths.py) and KIOKU_STOCK_IPA (Kioku RWKV's own IPA,
if set).

    python3 t70_audit_startup.py
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import plistlib
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
sys.path.insert(0, KIT)
import patch_ipa  # noqa: E402
from paths import IPA  # noqa: E402
from tools.ipa import archive, bytecode, points  # noqa: E402

safestart = None  # kioku.custom.core.safestart, imported in main() (compileall's workers import this file)
STOCK = os.environ.get("KIOKU_STOCK_IPA", "")
FAILS: list[str] = []
N = [0]
APP = "Payload/Kioku.app/"


def check(name: str, ok: object, detail: object = "") -> None:
    N[0] += 1
    if ok:
        print("ok", name)
    else:
        FAILS.append(name)
        print("FAIL", name, str(detail)[:600])


def make_ipa(path: str, files: dict, dirs: tuple = ()) -> None:
    """files: name -> (data, mode, date)."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for d in dirs:
            info = zipfile.ZipInfo(d, (2026, 12, 1, 10, 0, 0))
            info.external_attr = (stat.S_IFDIR | 0o755) << 16 | 0x10
            z.writestr(info, b"")
        for name, (data, mode, date) in files.items():
            info = zipfile.ZipInfo(name, date)
            info.external_attr = (stat.S_IFREG | mode) << 16
            z.writestr(info, data)


# ---- a zip read record by record -----------------------------------------------------------
def scan(path: str) -> dict:
    """The zip's records parsed by hand: what an installer that reads local headers
    (or the central directory) would see. problems lists anything that disagrees."""
    with open(path, "rb") as f:
        data = f.read()
    problems: list[str] = []
    end = data.rfind(b"PK\x05\x06")
    if end < 0:
        return {"problems": ["no end of central directory"], "entries": []}
    _, _, _, _, count, cd_size, cd_off, comment = struct.unpack("<IHHHHIIH", data[end:end + 22])
    zip64 = data.rfind(b"PK\x06\x06", max(0, end - 200), end) >= 0
    entries, p = [], cd_off
    for _ in range(count):
        (sig, made, _need, flags, method, mtime, mdate, crc, csize, usize, nlen, xlen, clen, _d, _i, eattr,
         off) = struct.unpack("<IHHHHHHIIIHHHHHII", data[p:p + 46])
        if sig != 0x02014B50:
            problems.append(f"central directory record {len(entries)}: bad signature")
            break
        entries.append({"name": data[p + 46:p + 46 + nlen].decode("utf-8", "replace"), "made": made, "flags": flags,
                        "method": method, "dos": (mdate, mtime), "crc": crc, "csize": csize, "usize": usize,
                        "mode": eattr >> 16, "off": off})
        p += 46 + nlen + xlen + clen
    if p != cd_off + cd_size or (p != end and not zip64):
        problems.append(f"central directory ends at {p}, says {cd_off + cd_size}, end record at {end}")
    spans = []
    for e in entries:
        o = e["off"]
        sig, _need, flags, method, mtime, mdate, crc, csize, usize, nlen, xlen = struct.unpack(
            "<IHHHHHIIIHH", data[o:o + 30])
        name = data[o + 30:o + 30 + nlen].decode("utf-8", "replace")
        if sig != 0x04034B50 or name != e["name"]:
            problems.append(f"{e['name']}: local header {hex(sig)} {name!r}")
            continue
        if (flags, method, (mdate, mtime)) != (e["flags"], e["method"], e["dos"]):
            problems.append(f"{e['name']}: local flags/method/date differ from the central directory")
        if not flags & 0x8 and (crc, csize, usize) != (e["crc"], e["csize"], e["usize"]):
            problems.append(f"{e['name']}: local CRC/sizes differ from the central directory")
        start = o + 30 + nlen + xlen
        stop = start + e["csize"]
        if flags & 0x8:
            stop += 16 if data[stop:stop + 4] == b"PK\x07\x08" else 12
        spans.append((o, stop, e["name"]))
        raw = data[start:start + e["csize"]]
        if method == 8:
            d = zlib.decompressobj(-15)
            try:
                body = d.decompress(raw) + d.flush()
            except zlib.error as ex:
                problems.append(f"{e['name']}: {ex}")
                continue
            if not d.eof or d.unused_data:
                problems.append(f"{e['name']}: the deflate stream doesn't end with the entry")
        elif method == 0:
            body = raw
        else:
            problems.append(f"{e['name']}: method {method}")
            continue
        if len(body) != e["usize"] or zlib.crc32(body) != e["crc"]:
            problems.append(f"{e['name']}: size or CRC wrong")
    spans.sort()
    for (_, a1, an), (b0, _, bn) in zip(spans, spans[1:]):
        if b0 != a1:
            problems.append(f"{'overlap' if b0 < a1 else 'gap'} between {an} and {bn}")
    if spans and (spans[0][0] != 0 or spans[-1][1] != cd_off):
        problems.append("entries don't run from the start to the central directory")
    return {"problems": problems, "entries": entries, "zip64": zip64, "comment": comment}


# ---- the start guard -----------------------------------------------------------------------
def guard_section(tmp: str) -> None:
    docs = os.path.join(tmp, "docs")
    folder = os.path.join(tmp, "kit")  # BUILD.json's folder (the kit's, in the app)
    os.makedirs(docs)
    os.makedirs(folder)
    here = safestart.assets.KIT

    def write_build(built: str) -> None:
        with open(os.path.join(folder, "BUILD.json"), "w") as f:
            json.dump({"bundle_version": "19.69.0", "anki_hash": "98489228", "kioku": "26.11", "kioku_build": "19",
                       "anki": "26.11b1+fsrs7", "built": built}, f)

    def start() -> str:
        safestart._off = ""
        safestart._settled = False
        return safestart.begin(docs)

    def state() -> dict:
        with open(os.path.join(docs, safestart.STATE)) as f:
            return json.load(f)

    safestart.assets.KIT = folder
    try:
        write_build("2026-12-20T04:16:29+00:00")  # the -69 IPA on the phone
        first = safestart.key()
        start()
        safestart.settled()
        check("guard: the -69 IPA started fine: proven", state()["proven"] is True)
        start()
        check("guard: the same IPA again (SideStore's re-signing keeps BUILD.json): still proven, not counted",
              state()["proven"] is True and state()["unfinished"] == 0 and safestart.key() == first)
        write_build("2026-12-20T10:51:14+00:00")  # an IPA built from kit-70 before VERSION is raised
        info = safestart.build_info()
        old = "|".join(str(info.get(k, "")) for k in ("bundle_version", "anki_hash", "kit_running"))
        check("guard: such an IPA had the -69 IPA's key up to -69 (bundle version, Anki, VERSION alike)",
              old == first.rsplit("|", 2)[0], (old, first))
        check("guard: its key now differs (when it was made)", safestart.key() != first, safestart.key())
        check("guard: its first start is counted, not taken as proven",
              start() == "" and state()["unfinished"] == 1 and state()["proven"] is False, state())
        start()
        off = start()
        check("guard: two starts of it that don't finish: the third runs without the kit",
              off.startswith("Kioku didn't finish starting 2 times"), off)
        write_build("2026-12-20T04:16:29+00:00")
        check("guard: the IPA before it again: a build of its own, tried again", start() == "")
        os.remove(os.path.join(folder, "BUILD.json"))
        check("guard: no BUILD.json (an IPA patched before -42): still a key", safestart.key().count("|") == 4)
    finally:
        safestart.assets.KIT = here
        safestart._off = ""
        safestart._settled = False


# ---- the IPA writer ------------------------------------------------------------------------
def dates_section(tmp: str) -> None:
    """An entry dated 0: the build stopped since -70 kept the files' dates."""
    src = os.path.join(tmp, "dated0.ipa")
    zero = (1980, 0, 0, 0, 0, 0)  # DOS date 0, as some zip tools write
    make_ipa(src, {APP + "Kioku": (b"\xcf\xfa\xed\xfe" + bytes(3000), 0o755, (2026, 12, 17, 16, 47, 4)),
                   APP + "kept.txt": (b"kept " * 200, 0o644, zero),
                   APP + "changed.txt": (b"old " * 200, 0o644, zero)},
             dirs=("Payload/", APP))
    tree = os.path.join(tmp, "tree")
    archive.extract(src, tree)
    with open(os.path.join(tree, "Payload", "Kioku.app", "changed.txt"), "wb") as f:
        f.write(b"new " * 200)
    out = os.path.join(tmp, "dated0-out.ipa")
    try:
        counts = archive.pack(tree, out, reuse=src)
        error = ""
    except ValueError as e:
        counts, error = {}, str(e)
    check("pack: an entry dated 0 doesn't stop the build (-70: 'timestamps before 1980')", not error and
          counts == {"copied": 2, "compressed": 1}, (error, counts))
    if not error:
        with zipfile.ZipFile(out) as z:
            kept, changed = z.getinfo(APP + "kept.txt"), z.getinfo(APP + "changed.txt")
            check("pack: the unchanged one copied with its own date fields; the changed one with its new date",
                  kept.date_time == zero and z.read(APP + "kept.txt") == b"kept " * 200
                  and changed.date_time[0] >= 2026 and z.read(APP + "changed.txt") == b"new " * 200,
                  (kept.date_time, changed.date_time))
            check("pack: the IPA reads back", z.testzip() is None and not scan(out)["problems"], scan(out)["problems"])
    every = os.path.join(tmp, "dated0-all.ipa")
    try:
        archive.pack(tree, every, reuse=None)
        with zipfile.ZipFile(every) as z:
            error, when = "", z.getinfo(APP + "kept.txt").date_time
    except ValueError as e:
        error, when = str(e), None
    check("pack: …and without copying (compressed again): dated 1 Jan 1980", not error
          and when == (1980, 1, 1, 0, 0, 0), (error, when))


class _Unseekable(io.RawIOBase):
    """A stream zipfile can't seek: it writes data descriptors, as streaming tools do."""

    def __init__(self, f: io.BufferedWriter) -> None:
        self.f = f

    def writable(self) -> bool:
        return True

    def write(self, b: bytes) -> int:
        return self.f.write(b)

    def seekable(self) -> bool:
        return False


def streamed_section(tmp: str) -> None:
    src = os.path.join(tmp, "streamed.ipa")
    big = os.urandom(40_000) + b"a" * 90_000
    with open(src, "wb") as raw, zipfile.ZipFile(_Unseekable(raw), "w", zipfile.ZIP_DEFLATED) as z:
        for d in ("Payload/", APP):
            info = zipfile.ZipInfo(d, (2026, 12, 1, 10, 0, 0))
            info.external_attr = (stat.S_IFDIR | 0o755) << 16 | 0x10
            z.writestr(info, b"")
        for name, data, mode in ((APP + "Kioku", big, 0o755), (APP + "Info.plist", b"<plist/>", 0o644)):
            info = zipfile.ZipInfo(name, (2026, 12, 17, 16, 47, 4))
            info.external_attr = (stat.S_IFREG | mode) << 16
            info.extra = struct.pack("<HHB2I", 0x5455, 9, 3, 1766000000, 1766000000)[:13]  # Info-ZIP's UT
            z.writestr(info, data)
    flags = {e["name"]: e["flags"] for e in scan(src)["entries"]}
    tree = os.path.join(tmp, "streamed")
    archive.extract(src, tree)
    out = os.path.join(tmp, "streamed-out.ipa")
    counts = archive.pack(tree, out, reuse=src)
    s = scan(out)
    with zipfile.ZipFile(out) as z:
        same = z.read(APP + "Kioku") == big and (z.getinfo(APP + "Kioku").external_attr >> 16) == stat.S_IFREG | 0o755
    check("pack: from an IPA written by a streaming tool (data descriptors, extra fields): copied as it was, "
          "sizes in the headers, the binary the same with 0755",
          all(f & 0x8 for f in flags.values()) and counts == {"copied": 2, "compressed": 0}
          and not s["problems"] and all(e["flags"] == 0 for e in s["entries"]) and same, (counts, s["problems"]))
    unzip = shutil.which("unzip")
    if unzip:
        run = subprocess.run([unzip, "-tq", out], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        check("pack: Info-ZIP's unzip -t finds no errors in it", run.returncode == 0, run.stdout[-300:])
    # a pack that stops in the middle of copying (an IPA that ends early): no IPA, no part
    before = open(out, "rb").read()
    write_raw, calls = archive._write_raw, [0]

    def failing(*args, **kwargs):
        calls[0] += 1
        if calls[0] == 2:
            raise OSError("Kioku: the IPA ends early")
        return write_raw(*args, **kwargs)

    archive._write_raw = failing
    try:
        archive.pack(tree, out, reuse=src)
        stopped = False
    except OSError:
        stopped = True
    finally:
        archive._write_raw = write_raw
    check("pack: stopping in the middle of copying leaves the IPA that was there and no .part",
          stopped and open(out, "rb").read() == before and not os.path.exists(out + ".part"))


def bytecode_section(tmp: str) -> None:
    """precompile's message: the bytecode made, not only the files that were new."""
    version = f"python{sys.version_info[0]}.{sys.version_info[1]}"
    app = os.path.join(tmp, "Kioku.app")
    for rel in ("app/kioku/a.py", "app_packages/b.py", f"python/lib/{version}/c.py"):
        os.makedirs(os.path.dirname(os.path.join(app, rel)), exist_ok=True)
        with open(os.path.join(app, rel), "w") as f:
            f.write("x = 1\n")
    first = bytecode.precompile(app)
    again = bytecode.precompile(app)  # an IPA patched before: all its bytecode made again
    with open(os.path.join(app, "app", "kioku", "d.py"), "w") as f:
        f.write("y = 2\n")
    more = bytecode.precompile(app)
    check("bytecode: the message counts what was made (3; patched again 3, was 0; one more file 4, was 1)",
          first.startswith("bytecode for 3 modules") and again.startswith("bytecode for 3 modules")
          and more.startswith("bytecode for 4 modules"), (first, again, more))


def checks_section(tmp: str) -> None:
    """The windows ankiwindows.py knows by class name: compat checks them on the phone;
    the build checks them too now (a build that renamed one was published)."""
    import ast

    classes = []
    tree = ast.parse(open(os.path.join(KIT, "custom", "core", "compat.py"), encoding="utf-8").read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "WINDOWS":
            classes += [row[:2] for row in ast.literal_eval(node.value)]
    needles = {needle for _, needle, _ in points.listed() if isinstance(needle, str)}
    missing = [cls for _, cls in classes if f"class {cls}(" not in needles]
    check(f"CHECKS: the {len(classes)} windows compat checks by class name are checked when an IPA is built",
          len(classes) == 9 and not missing, missing)
    app = os.path.join(tmp, "Kioku.app")
    os.makedirs(os.path.join(app, "app_packages", "aqt"))
    with open(os.path.join(app, "app_packages", "aqt", "customstudy.py"), "w") as f:
        f.write("class CustomStudyDialog(QDialog):\n    pass\n")
    found = [p for p in points.check(app) if p.startswith("app_packages/aqt/customstudy.py")]
    check("CHECKS: a renamed window class is reported (the update workflow holds the build back)",
          found == ["app_packages/aqt/customstudy.py: 'class CustomStudy(' not found "
                    "(iOS look for Anki's Custom Study window)"], found)


def docs_section() -> None:
    wrong = [name for name in ("core/compat.py", "__init__.py")
             if "tools/patch_ipa.py" in open(os.path.join(KIT, "custom", name), encoding="utf-8").read()]
    check("docs: patch_ipa.py named where it is (the kit's top level)", not wrong, wrong)


# ---- real builds ---------------------------------------------------------------------------
def real_section(tmp: str, source: str, label: str) -> None:
    out = os.path.join(tmp, f"{label}.ipa")
    with contextlib.redirect_stdout(io.StringIO()):
        report = patch_ipa.patch(source, out, os.path.join(KIT, "custom"), here=KIT)
    check(f"{label}: all patch points found", report["moved"] == [], report["moved"])
    s = scan(out)
    check(f"{label}: every record agrees (local headers, central directory, deflate streams, CRCs, no gaps)",
          not s["problems"], s["problems"][:5])
    check(f"{label}: made by Unix (modes read), no zip64, no comment",
          all(e["made"] >> 8 == 3 for e in s["entries"]) and not s["zip64"] and not s["comment"])
    zi, zo = zipfile.ZipFile(source), zipfile.ZipFile(out)
    si, oi = {i.filename: i for i in zi.infolist()}, {i.filename: i for i in zo.infolist()}
    # (a kit module this version removed is gone on purpose: the base IPA carries an older kit)
    gone = "Payload/Kioku.app/app/kioku/custom/"
    kit_now = {os.path.splitext(f)[0] for _, _, names in os.walk(os.path.join(os.path.dirname(HERE), "custom")) for f in names}
    lost = sorted(f for f in set(si) - set(oi)
                  if not (f.startswith(gone) and os.path.basename(f).split(".")[0] not in kit_now))
    check(f"{label}: no entry of the IPA lost ({len(si)} in, {len(oi)} out)", not lost, lost[:5])
    modes = [n for n in si if n in oi and si[n].external_attr >> 16 != oi[n].external_attr >> 16]
    check(f"{label}: every entry keeps its mode and type", not modes, modes[:5])
    kit = (APP + "app/kioku/custom/", *(APP + p for p in ("AnkiIcon", "AnkiDarkIcon", "AnkiTintedIcon", "KiokuDarkIcon", "KiokuTintedIcon")), APP + "Frameworks/google._upb._message.framework/",
           APP + "app_packages/google/_upb/",
           # (-135: GitHub also starts from the build before, in which these two are as patch_ipa writes them)
           APP + "app/kioku/__main__.py", APP + "LaunchScreen.storyboardc/")
    moved = [n for n in si if n in oi and not n.endswith("/") and si[n].CRC == oi[n].CRC
             and si[n].date_time != oi[n].date_time and not n.startswith(kit) and not n.endswith(".pyc")]
    check(f"{label}: unchanged files keep their dates", not moved, moved[:5])
    info = plistlib.loads(zo.read(APP + "Info.plist"))
    exe = APP + info["CFBundleExecutable"]
    check(f"{label}: the main binary ({info['CFBundleExecutable']}) the same bytes, 0755",
          zo.read(exe) == zi.read(exe) and oi[exe].external_attr >> 16 == stat.S_IFREG | 0o755)
    macho = []
    for name, i in oi.items():
        if not name.endswith("/") and i.file_size >= 4:
            with zo.open(i) as f:
                if f.read(4) in (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe"):
                    macho.append(name)
    still = [n for n in macho if not (oi[n].external_attr >> 16) & 0o111]
    check(f"{label}: every Mach-O file ({len(macho)}) executable", macho and not still, still[:5])
    pyc = sum(1 for n in oi if n.endswith(".pyc"))
    check(f"{label}: the bytecode message counts all the bytecode in the IPA ({pyc})",
          report["bytecode"].startswith(f"bytecode for {pyc} modules"), report["bytecode"])
    built = json.loads(zo.read(APP + "app/kioku/custom/BUILD.json"))
    check(f"{label}: BUILD.json says when it was made (the guard's key)", bool(built.get("built")), built)
    zi.close()
    zo.close()
    os.remove(out)


def main() -> None:
    global safestart
    sys.path.insert(0, os.path.join(HERE, "env"))  # kioku.custom is this kit (env/kioku's path)
    from kioku.custom.core import safestart as module

    safestart = module
    with tempfile.TemporaryDirectory() as tmp:
        for name, section in (("guard", guard_section), ("dates", dates_section), ("streamed", streamed_section),
                              ("bytecode", bytecode_section), ("checks", checks_section)):
            os.makedirs(os.path.join(tmp, name))
            section(os.path.join(tmp, name))
        docs_section()
        for source, label in ((STOCK, "stock IPA"), (IPA, "patched IPA")):
            if source and os.path.isfile(source):
                real_section(tmp, source, label)
            else:
                print(f"({label}: {source or 'KIOKU_STOCK_IPA not set'}: not built)")
    print(f"{N[0] - len(FAILS)} of {N[0]} passed")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":  # (compileall's workers start this file again in their own processes)
    main()
