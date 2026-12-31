"""-70 (tooling): patch_ipa.py and tools/kioku_update.py.

-70, a review of every part of the app's code. What changed in the
build and update tools, each checked here:

- pack() copies every entry the kit leaves alone from Kioku's IPA as it was (its
  compressed bytes and date; size, date and CRC tell, as a CRC alone can match a
  changed file) instead of inflating and deflating 350 MB again; the IPA is
  written beside the output and renamed when complete; extract() keeps the files'
  dates, refuses members and symlinks outside the app and makes symlinks last;
  --from takes only the kit and the icons out of the old IPA.
- CHECKS: every name compat.py checks on the phone (and every Anki hook the kit
  uses) is checked when an IPA is built, so the update workflow holds back a build
  that moved one; needles that also matched another class's method or a longer
  name are exact now (scoped pairs for methods many classes share).
- the compiled protobuf hook imports traceback itself; an iPad icon list made from
  nothing keeps Kioku's primary icon; messages for an IPA that is missing, cut
  short, not Kioku's, or patched before (icons and protobuf kept).
- kioku_update: a source without sha256 still shows new builds; "Run workflow" on a
  held-back build builds it again; the harness's crash at exit after a passing
  test isn't a failure; no test results hold a build back; upstream.json follows
  the renamed repository.

Needs KIOKU_APP (CHECKS against Kioku's and Anki's files). With the patched IPA
(KIOKU_IPA, see paths.py) it also builds it and
times the build with and without the copying.

    python3 t70_tooling.py
"""
from __future__ import annotations

import ast
import contextlib
import glob
import importlib.util
import io
import json
import os
import plistlib
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import time
import types
import zipfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
sys.path[:0] = [KIT, os.path.join(KIT, "tools")]
import kioku_update  # noqa: E402
import patch_ipa  # noqa: E402
import run  # noqa: E402
from paths import APP, IPA  # noqa: E402
from tools.ipa import archive, hooks, infoplist, kit as ipa_kit, points  # noqa: E402

FAILS: list[str] = []
N = [0]


def check(name: str, ok: object, detail: object = "") -> None:
    N[0] += 1
    if ok:
        print("ok", name)
    else:
        FAILS.append(name)
        print("FAIL", name, str(detail)[:600])


def exits(fn, *args, **kwargs) -> str:
    """The message fn exits with ("" if it returns)."""
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            fn(*args, **kwargs)
    except SystemExit as e:
        return str(e.code)
    return ""


def same_crc(data: bytes, like: bytes) -> bytes:
    """data (as long as like) with its last 4 bytes chosen so that its CRC-32 is like's:
    CRC-32 is linear in the bits of a message of one length, so the 32 bits' effects
    are combined to reach like's (Gaussian elimination over GF(2))."""
    base = data[:-4] + bytes(4)
    c0 = zlib.crc32(base)
    basis: dict[int, tuple[int, int]] = {}
    for i in range(32):
        flipped = bytearray(base)
        flipped[len(base) - 4 + i // 8] ^= 1 << (i % 8)
        col, comb = zlib.crc32(bytes(flipped)) ^ c0, 1 << i
        while col and (col.bit_length() - 1) in basis:
            bcol, bcomb = basis[col.bit_length() - 1]
            col, comb = col ^ bcol, comb ^ bcomb
        if col:
            basis[col.bit_length() - 1] = (col, comb)
    want, pick = zlib.crc32(like) ^ c0, 0
    while want:
        bcol, bcomb = basis[want.bit_length() - 1]
        want, pick = want ^ bcol, pick ^ bcomb
    return data[:-4] + pick.to_bytes(4, "little")


def raw_bytes(path: str, info: zipfile.ZipInfo) -> bytes:
    """An entry's compressed bytes as stored."""
    with open(path, "rb") as f:
        f.seek(info.header_offset)
        head = f.read(30)
        n, m = struct.unpack("<HH", head[26:30])
        f.seek(info.header_offset + 30 + n + m)
        return f.read(info.compress_size)


# ---- CHECKS --------------------------------------------------------------------------------
def checks_section() -> None:
    entries = points.listed()
    check("CHECKS: no entry twice", len({(r, repr(n)) for r, n, _ in entries}) == len(entries))
    if APP and os.path.isdir(APP):
        present = [e for e in entries if os.path.isfile(os.path.join(APP, e[0]))]
        missing_files = sorted({e[0] for e in entries} - {e[0] for e in present})
        moved = [p for p in points.check(APP) if p.split(":")[0] not in missing_files]
        check(f"CHECKS: every patch point found in KIOKU_APP ({len(present)} of {len(entries)}; files not in "
              f"this unpacked app: {', '.join(missing_files) or 'none'})", not moved, moved)
        # definitions are unique (or scoped); a needle that also matches a longer name or
        # another class's method would keep passing after the one the kit needs moved
        loose = []
        for rel, needle, _ in present:
            text = open(os.path.join(APP, rel), encoding="utf-8").read()
            if isinstance(needle, tuple):
                if text.count(needle[0]) != 1:
                    loose.append((rel, needle, text.count(needle[0])))
            elif needle.lstrip().startswith(("def ", "class ", "function ")) and text.count(needle) != 1:
                loose.append((rel, needle, text.count(needle)))
        check("CHECKS: each def/class/function needle names one place (scoped where shared)", not loose, loose)
    else:
        check("CHECKS: KIOKU_APP set (unpacked app)", False, APP)

    # needle_in's pairs: inside the class only
    text = ("class Toolbar:\n    def draw(self):\n        pass\n\n    @property\n    def x(self): pass\n\n"
            "@decorator\nclass BottomBar(Toolbar):\n    def redraw(self):\n        pass\n")
    check("scoped needle: found in its class", points.is_in(text, ("class Toolbar:", "def draw(")))
    check("scoped needle: a method of the next class isn't the class's",
          not points.is_in(text, ("class Toolbar:", "def redraw(")))
    check("scoped needle: a missing class is not found", not points.is_in(text, ("class Other:", "def draw(")))
    gone = text.replace("    def draw(self):", "    def drawn(self):").replace("def redraw(", "def draw(")
    check("scoped needle: Toolbar.draw gone, BottomBar.draw left: reported (a plain needle wasn't)",
          not points.is_in(gone, ("class Toolbar:", "def draw(")) and "def draw(" in gone)

    # every name compat.py checks on the phone has a needle here
    names: set[str] = set()
    tree = ast.parse(open(os.path.join(KIT, "custom", "core", "compat.py"), encoding="utf-8").read())
    tables = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "missing":
            names |= {a.value for a in node.args[1:] if isinstance(a, ast.Constant) and isinstance(a.value, str)}
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in ("ANKI", "KIOKU", "SCRIPT", "WINDOWS"):
            tables[node.targets[0].id] = ast.literal_eval(node.value)
    for _where, some, _what in tables["ANKI"] + tables["KIOKU"]:
        names |= set(some.split())
    names |= set(tables["SCRIPT"]) | {f"self.{n} = " for *_, some in tables["WINDOWS"] for n in some.split()}
    check("compat's tables are read here", len(names) > 170, len(names))
    texts = " ".join(n if isinstance(n, str) else " ".join(n) for _, n, _ in entries)
    unchecked = sorted(n for n in names if n.split("__")[-1] not in texts)
    check(f"CHECKS: every one of the {len(names)} names compat.py checks on the phone is checked at build time",
          not unchecked, unchecked)
    hooks = set()
    for path in glob.glob(os.path.join(KIT, "custom", "**", "*.py"), recursive=True):
        src = open(path, encoding="utf-8").read()
        hooks |= {h for h in __import__("re").findall(r"gui_hooks\.([a-z_]+)", src)}
    unchecked = sorted(h for h in hooks if h not in texts)
    check(f"CHECKS: every Anki hook the kit uses ({len(hooks)}) is checked", not unchecked, unchecked)


# ---- extract and pack ----------------------------------------------------------------------
def make_ipa(path: str, files: dict, dirs: tuple = (), links: dict | None = None, stored: tuple = ()) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for d in dirs:
            info = zipfile.ZipInfo(d.rstrip("/") + "/", (2026, 12, 1, 10, 0, 0))
            info.external_attr = (stat.S_IFDIR | 0o755) << 16 | 0x10
            z.writestr(info, b"")
        for name, (data, mode) in files.items():
            info = zipfile.ZipInfo(name, (2026, 12, 17, 16, 47, 4))
            info.external_attr = (stat.S_IFREG | mode) << 16
            info.compress_type = zipfile.ZIP_STORED if name in stored else zipfile.ZIP_DEFLATED
            z.writestr(info, data)
        for name, target in (links or {}).items():
            info = zipfile.ZipInfo(name, (2026, 12, 1, 10, 0, 0))
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(info, target)


def pack_section(tmp: str) -> None:
    app = "Payload/Kioku.app/"
    big = os.urandom(200_000) + b"x" * 300_000
    files = {
        app + "Kioku": (big, 0o755),
        app + "Info.plist": (plistlib.dumps({"CFBundleVersion": "19"}, fmt=plistlib.FMT_BINARY), 0o644),
        app + "app/kioku/__main__.py": (b"def main():\n    pass\n", 0o644),
        app + "app/kioku/caf\u00e9.txt": ("non-ASCII name".encode(), 0o600),
        app + "Frameworks/x.framework/x.origin": (b"app_packages/x.fwork", 0o644),
    }
    src = os.path.join(tmp, "src.ipa")
    make_ipa(src, files, dirs=("Payload/", app, app + "app/", app + "app/kioku/", app + "Frameworks/",
                               app + "Frameworks/x.framework/", app + "empty/"),
             links={app + "link": "Kioku"}, stored=(app + "Frameworks/x.framework/x.origin",))
    tree = os.path.join(tmp, "tree")
    archive.extract(src, tree)
    a = os.path.join(tree, "Payload", "Kioku.app")
    check("extract: modes kept (755, 600)", stat.S_IMODE(os.stat(os.path.join(a, "Kioku")).st_mode) == 0o755
          and stat.S_IMODE(os.stat(os.path.join(a, "app", "kioku", "caf\u00e9.txt")).st_mode) == 0o600)
    check("extract: symlink and empty folder", os.path.islink(os.path.join(a, "link"))
          and os.readlink(os.path.join(a, "link")) == "Kioku" and os.path.isdir(os.path.join(a, "empty")))
    when = time.localtime(os.path.getmtime(os.path.join(a, "Kioku")))[:6]
    check("extract: a file keeps its date", when == (2026, 12, 17, 16, 47, 4), when)
    # the kit's changes, and Finder's leftovers
    with open(os.path.join(a, "app", "kioku", "__main__.py"), "a") as f:
        f.write("# hook\n")
    for junk in (".DS_Store", "._Kioku"):
        open(os.path.join(a, junk), "w").close()
    out = os.path.join(tmp, "out.ipa")
    counts = archive.pack(tree, out, reuse=src)
    zs, zo = zipfile.ZipFile(src), zipfile.ZipFile(out)
    si, oi = {i.filename: i for i in zs.infolist()}, {i.filename: i for i in zo.infolist()}
    check("pack: the same entries, without .DS_Store and ._ files", set(si) == set(oi),
          sorted(set(si) ^ set(oi)))
    unchanged = [n for n in si if not si[n].is_dir() and n != app + "app/kioku/__main__.py"
                 and not stat.S_ISLNK(si[n].external_attr >> 16)]
    same = [n for n in unchanged if raw_bytes(src, si[n]) == raw_bytes(out, oi[n])
            and si[n].date_time == oi[n].date_time and si[n].compress_type == oi[n].compress_type]
    check(f"pack: the {len(unchanged)} unchanged files copied as they were (bytes, date, stored or deflated)",
          sorted(same) == sorted(unchanged) and counts == {"copied": len(unchanged), "compressed": 1},
          (counts, sorted(set(unchanged) - set(same))))
    check("pack: the changed file compressed again with its new content",
          zo.read(app + "app/kioku/__main__.py").endswith(b"# hook\n")
          and oi[app + "app/kioku/__main__.py"].compress_type == zipfile.ZIP_DEFLATED)
    check("pack: modes, symlink and empty folder kept",
          (oi[app + "Kioku"].external_attr >> 16) == (stat.S_IFREG | 0o755)
          and stat.S_ISLNK(oi[app + "link"].external_attr >> 16) and zo.read(app + "link") == b"Kioku"
          and app + "empty/" in oi and oi[app + "empty/"].date_time == (2026, 12, 1, 10, 0, 0))
    check("pack: every entry reads back (CRC)", zo.testzip() is None)
    unzip = shutil.which("unzip")
    if unzip:
        run = subprocess.run([unzip, "-tq", out], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        check("pack: Info-ZIP's unzip -t finds no errors", run.returncode == 0, run.stdout[-300:])
    out2 = os.path.join(tmp, "out2.ipa")
    archive.pack(tree, out2, reuse=src)
    check("pack: the same tree packs to the same bytes", open(out, "rb").read() == open(out2, "rb").read())
    # without the copying (zipfile changed): everything compressed, the same files
    saved = archive._RAW_ATTRS
    archive._RAW_ATTRS = saved + ("_no_such_attribute",)
    try:
        out3 = os.path.join(tmp, "out3.ipa")
        counts3 = archive.pack(tree, out3, reuse=src)
    finally:
        archive._RAW_ATTRS = saved
    z3 = zipfile.ZipFile(out3)
    check("pack: if zipfile changed, every file is compressed again, the same content",
          counts3 == {"copied": 0, "compressed": len(unchanged) + 1} and z3.testzip() is None
          and all(z3.read(n) == zo.read(n) for n in oi), counts3)
    # a file the kit changed whose size and CRC are still the old entry's (CRC-32 is no
    # proof): its date says it changed, so it is compressed with its new content
    cafe = app + "app/kioku/caf\u00e9.txt"
    forged = same_crc(b"NON-ascii NAME", like=zs.read(cafe))
    with open(os.path.join(tree, *cafe.split("/")), "wb") as f:
        f.write(forged)
    out4 = os.path.join(tmp, "out4.ipa")
    archive.pack(tree, out4, reuse=src)
    with zipfile.ZipFile(out4) as z4:
        check("pack: a changed file with the old one's size and CRC-32 isn't taken for it (its date)",
              zlib.crc32(forged) == si[cafe].CRC and len(forged) == si[cafe].file_size
              and forged != zs.read(cafe) and z4.read(cafe) == forged, z4.read(cafe))
    # a pack that stops leaves the old IPA, and no part file
    before = open(out, "rb").read()
    write = zipfile.ZipFile.write
    zipfile.ZipFile.write = lambda *a, **k: (_ for _ in ()).throw(OSError("disk full"))
    try:
        archive.pack(tree, out, reuse=None)
        stopped = False
    except OSError:
        stopped = True
    finally:
        zipfile.ZipFile.write = write
    check("pack: a build that stops leaves no half IPA (the old one stays, no .part)",
          stopped and open(out, "rb").read() == before and not os.path.exists(out + ".part"))
    # members outside the app
    for bad, label in (("../evil.txt", ".."), ("/abs.txt", "absolute")):
        ipa = os.path.join(tmp, "bad.ipa")
        make_ipa(ipa, {bad: (b"x", 0o644)})
        dest = os.path.join(tmp, "bad", label)
        msg = exits(archive.extract, ipa, dest)
        check(f"extract: a member outside the app ({label}) stops the build",
              "outside the app" in msg and not os.path.exists(os.path.join(tmp, "bad", "evil.txt")), msg)
    outside = os.path.join(tmp, "outside")
    os.makedirs(outside, exist_ok=True)
    # (outside is tmp/outside; dest is tmp/linked/<label>, the app in it Payload/K.app)
    for links, label in (({"Payload/K.app/lnk": outside}, "absolute"),
                         ({"Payload/K.app/lnk": "../../../../outside"}, ".."),
                         ({"Payload/K.app/up": "..", "Payload/K.app/lnk": "up/../../../outside"}, "a chain")):
        ipa = os.path.join(tmp, "link.ipa")
        make_ipa(ipa, {"Payload/K.app/x.txt": (b"x", 0o644)}, links=links)
        msg = exits(archive.extract, ipa, os.path.join(tmp, "linked", label.replace(" ", "_")))
        check(f"extract: a symlink out of the app ({label}) stops the build",
              "symlink out of the app" in msg and "lnk" in msg and not os.listdir(outside), msg)
    ipa = os.path.join(tmp, "link.ipa")
    make_ipa(ipa, {"Payload/K.app/lnk/x.txt": (b"x", 0o644), "Payload/K.app/inner/y.txt": (b"y", 0o644)},
             links={"Payload/K.app/lnk": "inner"})
    msg = exits(archive.extract, ipa, os.path.join(tmp, "linked", "both"))
    check("extract: nothing written through a symlink from the IPA (a folder and a symlink of one name)",
          not os.listdir(outside) and "both a folder and a symlink" in msg
          and not os.path.exists(os.path.join(tmp, "linked", "both", "Payload", "K.app", "inner", "x.txt")),
          (os.listdir(outside), msg))
    ipa = os.path.join(tmp, "link.ipa")
    make_ipa(ipa, {"Payload/K.app/Frameworks/F.framework/Versions/A/F": (b"f", 0o755)},
             links={"Payload/K.app/Frameworks/F.framework/Versions/Current": "A",
                    "Payload/K.app/Frameworks/F.framework/F": "Versions/Current/F"})
    dest = os.path.join(tmp, "linked", "framework")
    msg = exits(archive.extract, ipa, dest)
    fw = os.path.join(dest, "Payload", "K.app", "Frameworks", "F.framework")
    check("extract: a framework's own symlinks are made (inside the app)",
          not msg and os.readlink(os.path.join(fw, "F")) == "Versions/Current/F"
          and open(os.path.join(fw, "F"), "rb").read() == b"f", msg)
    check("--from: only the kit and the icons are taken out of the old IPA",
          patch_ipa._kit_or_icon("Payload/K.app/app/kioku/custom/x.py".split("/"))
          and patch_ipa._kit_or_icon("Payload/K.app/AnkiIcon60x60@2x.png".split("/"))
          and not patch_ipa._kit_or_icon("Payload/K.app/app/kioku/windows.py".split("/"))
          and not patch_ipa._kit_or_icon("Payload/K.app/Kioku".split("/")))


# ---- patch() on a stock-like IPA -----------------------------------------------------------
KIOKU_MAIN = '''"""Kioku entry point"""

import io
import os
import sys
import traceback

import kioku_platform as platform

DOCUMENTS = platform.documents_dir()


def _setup_environment() -> None:
    os.environ.setdefault("XDG_DATA_HOME", DOCUMENTS)


def main() -> None:
    _setup_environment()
    print("Kioku")
    try:
        from kioku import patches

        patches.apply()
        try:
            safemode.begin(DOCUMENTS)
        except Exception:
            traceback.print_exc()
    except SystemExit:
        pass
'''


def stock_ipa(path: str, ipad: bool = False) -> None:
    app = "Payload/Kioku.app/"
    icons = {"CFBundlePrimaryIcon": {"CFBundleIconFiles": ["AppIcon60x60"], "CFBundleIconName": "AppIcon"}}
    info = {"CFBundleIdentifier": "io.ankidesk.kioku", "CFBundleShortVersionString": "26.11", "CFBundleVersion": "19",
            "MinimumOSVersion": "17.0", "CFBundleExecutable": "Kioku", "CFBundleIcons": icons}
    if ipad:
        info["CFBundleIcons~ipad"] = icons
    make_ipa(path, {
        app + "Info.plist": (plistlib.dumps(info, fmt=plistlib.FMT_BINARY), 0o644),
        app + "Kioku": (b"\xcf\xfa\xed\xfe" + bytes(4000), 0o755),
        app + "app/kioku/__main__.py": (KIOKU_MAIN.encode(), 0o644),
        app + "app_packages/anki/buildinfo.py": (b"version = '26.11b1+fsrs7'\nbuildhash = '98489228'\n", 0o644),
        app + "app_packages/google/protobuf/__init__.py": (b"__version__ = '7.36.2'\n", 0o644),
        app + "python/lib/python3.13/os_stub.py": (b"x = 1\n", 0o644),
    })


def read(ipa: str, name: str) -> bytes:
    with zipfile.ZipFile(ipa) as z:
        return z.read("Payload/Kioku.app/" + name)


def patch_section(tmp: str) -> None:
    src = os.path.join(tmp, "stock.ipa")
    stock_ipa(src)
    out1, out2 = os.path.join(tmp, "p1.ipa"), os.path.join(tmp, "p2.ipa")
    with contextlib.redirect_stdout(io.StringIO()):
        r1 = patch_ipa.patch(src, out1, os.path.join(KIT, "custom"), here=KIT)
        patch_ipa.patch(out1, out2, os.path.join(KIT, "custom"), here=KIT, seq=3)
    main1, main2 = read(out1, "app/kioku/__main__.py").decode(), read(out2, "app/kioku/__main__.py").decode()
    lines = main1.split("\n")
    pb = lines.index("    " + hooks.PB_MARK)
    hook = lines.index("        " + hooks.HOOK_MARK)
    check("hooks: the protobuf hook right after _setup_environment(), the kit's after patches.apply()",
          lines[pb - 1] == "    _setup_environment()" and lines[hook - 1] == "        patches.apply()", main1)
    check("hooks: the protobuf hook imports traceback itself (Kioku's import not needed)",
          "import traceback as _tb" in "\n".join(lines[pb:pb + 10]) and "    traceback.print_exc()" not in
          "\n".join(lines[pb:pb + 8]))
    check("hooks: __main__.py still compiles", compile(main1, "__main__.py", "exec") is not None)
    check("hooks: a second patch changes nothing in __main__.py (one hook each)",
          main1 == main2 and main2.count(hooks.HOOK_MARK) == 1 and main2.count(hooks.PB_MARK) == 1)
    info = plistlib.loads(read(out1, "Info.plist"))
    pad = info.get("CFBundleIcons~ipad", {})
    check("icons: an iPad list made here keeps Kioku's primary icon",
          pad.get("CFBundlePrimaryIcon") == info["CFBundleIcons"]["CFBundlePrimaryIcon"]
          and "Anki" in pad.get("CFBundleAlternateIcons", {}), pad)
    stock_ipa(src, ipad=True)
    with contextlib.redirect_stdout(io.StringIO()):
        patch_ipa.patch(src, out1, os.path.join(KIT, "custom"), here=KIT)
    pad = plistlib.loads(read(out1, "Info.plist"))["CFBundleIcons~ipad"]
    check("icons: Kioku's own iPad list keeps its primary icon", pad["CFBundlePrimaryIcon"]["CFBundleIconFiles"] ==
          ["AppIcon60x60"] and len(pad["CFBundleAlternateIcons"]["Anki"]["CFBundleIconFiles"]) == 4, pad)
    check("report: files copied as they were, the rest compressed", r1["packed"]["copied"] >= 4, r1["packed"])
    # a kit folder with no icons or compiled protobuf, over an IPA patched before
    bare = os.path.join(tmp, "bare")
    os.makedirs(bare)
    with contextlib.redirect_stdout(io.StringIO()):
        r3 = patch_ipa.patch(out2, os.path.join(tmp, "p3.ipa"), os.path.join(KIT, "custom"), here=bare)
    check("re-patch without the kit's icons or protobuf: the IPA's kept, and said so",
          "kept" in r3["icons"] and "kept" in r3["fastpb"], (r3["icons"], r3["fastpb"]))
    # --from: the kit out of a patched IPA
    with contextlib.redirect_stdout(io.StringIO()):
        r4 = patch_ipa.patch(src, os.path.join(tmp, "p4.ipa"), from_ipa=out2, here=bare)
    check("--from: the kit and the icons come from the patched IPA",
          r4["kit"] == r1["kit"] and r4["icons"].startswith("alternate icon"), (r4["kit"], r4["icons"]))
    msg = exits(patch_ipa.patch, src, os.path.join(tmp, "p5.ipa"), from_ipa=src, here=bare)
    check("--from an IPA never patched: says so", "--from takes an IPA patched before" in msg, msg)

    # messages when something is missing
    msg = exits(patch_ipa.patch, os.path.join(tmp, "nope.ipa"), os.path.join(tmp, "x.ipa"), here=KIT)
    check("error: no such IPA", "no such file" in msg, msg)
    cut = os.path.join(tmp, "cut.ipa")
    with open(cut, "wb") as f:
        f.write(open(out1, "rb").read()[:5000])
    msg = exits(patch_ipa.patch, cut, os.path.join(tmp, "x.ipa"), here=KIT)
    check("error: an IPA cut short", "isn't a whole IPA" in msg, msg)
    other = os.path.join(tmp, "other.ipa")
    make_ipa(other, {"Payload/Other.app/Info.plist": (b"x", 0o644)})
    msg = exits(patch_ipa.patch, other, os.path.join(tmp, "x.ipa"), here=KIT)
    check("error: an IPA that isn't Kioku's", "not a Kioku IPA" in msg, msg)
    make_ipa(other, {"Data/x": (b"x", 0o644)})
    msg = exits(patch_ipa.patch, other, os.path.join(tmp, "x.ipa"), here=KIT)
    check("error: no Payload/*.app", "expected one Payload/*.app" in msg, msg)
    msg = exits(patch_ipa.patch, src, os.path.join(tmp, "no", "dir", "x.ipa"), here=KIT)
    check("error: the output's folder missing, before any work", "no folder" in msg, msg)
    kit = os.path.join(tmp, "kit")
    shutil.copytree(os.path.join(KIT, "custom"), kit, ignore=shutil.ignore_patterns("__pycache__"))
    with open(os.path.join(kit, "._look.py"), "wb") as f:
        f.write(b"\x00\x05\x16\x07AppleDouble\xff\xfe")
    check("syntax: macOS's ._ files ignored", ipa_kit.syntax(kit) == [], ipa_kit.syntax(kit))
    with open(os.path.join(kit, "broken.py"), "wb") as f:
        f.write(b"x = '\xff'\n")
    bad = ipa_kit.syntax(kit)
    check("syntax: a file that isn't UTF-8 is reported, not a crash", len(bad) == 1 and "broken.py" in bad[0], bad)


# ---- the real IPA --------------------------------------------------------------------------
def real_section(tmp: str) -> None:
    if not os.path.isfile(IPA):
        print(f"(no {IPA}: the build of the real IPA is not checked)")
        return
    out = os.path.join(tmp, "real.ipa")
    # read once before the builds are timed (the project's files are on a network mount: a
    # cold first read timed the first build at 13 s), and compared by this process's CPU
    # time, which other work on the machine doesn't change much (compileall's workers, the
    # same in both builds, aren't counted)
    with open(IPA, "rb") as f:
        while f.read(1 << 24):
            pass
    t, cpu = time.perf_counter(), time.process_time()
    with contextlib.redirect_stdout(io.StringIO()):
        r = patch_ipa.patch(IPA, out, os.path.join(KIT, "custom"), here=KIT)
    fast, fast_cpu = time.perf_counter() - t, time.process_time() - cpu
    check("real IPA: all patch points found", r["moved"] == [], r["moved"])
    kit_n = ipa_kit.number(os.path.join(KIT, "custom"))
    check("real IPA: build number <Kioku build>.<kit>.0", r["bundle_version"] == f"{r['kioku_build']}.{kit_n}.0",
          r["bundle_version"])
    zi, zo = zipfile.ZipFile(IPA), zipfile.ZipFile(out)
    si = {i.filename: i for i in zi.infolist()}
    alike = [i for i in zo.infolist() if i.filename in si and not i.is_dir() and si[i.filename].CRC == i.CRC]
    copied = [i for i in alike if si[i.filename].date_time == i.date_time]
    same = [i for i in copied if si[i.filename].compress_size == i.compress_size]
    check(f"real IPA: {len(copied)} unchanged files copied as they were (date, compressed size)",
          len(same) == len(copied) and r["packed"]["copied"] == len(copied) > 3000,
          (len(same), len(copied), r["packed"]))
    # the same content but put there again by the kit (its files, icons, compiled protobuf):
    # compressed again, with the kit's date (a CRC alone doesn't prove a file unchanged)
    kit_areas = ("Payload/Kioku.app/app/kioku/custom/", *(f"Payload/Kioku.app/{p}" for p in infoplist.ICON_PREFIXES),
                 "Payload/Kioku.app/Frameworks/google._upb._message.framework/",
                 "Payload/Kioku.app/app_packages/google/_upb/",
                 # (-135: GitHub also starts from the build before, in which these two are as patch_ipa writes them)
                 "Payload/Kioku.app/app/kioku/__main__.py", "Payload/Kioku.app/LaunchScreen.storyboardc/")
    put_again = [i.filename for i in alike if si[i.filename].date_time != i.date_time]
    check(f"real IPA: the {len(put_again)} files the kit put in again (same content) are all the kit's",
          all(n.startswith(kit_areas) for n in put_again), [n for n in put_again if not n.startswith(kit_areas)])
    t = time.perf_counter()
    check("real IPA: every entry reads back (CRC)", zo.testzip() is None)
    crc_s = time.perf_counter() - t
    # bytecode the phone uses: unchecked-hash .pyc of exactly the kit's sources
    magic = importlib.util.MAGIC_NUMBER
    bad = []
    for name in sorted(n for n in zo.namelist() if "/app/kioku/custom/" in n and n.endswith(".py")):
        pyc = os.path.join(os.path.dirname(name), "__pycache__",
                           os.path.basename(name)[:-3] + f".cpython-{sys.version_info[0]}{sys.version_info[1]}.pyc")
        head = zo.read(pyc)[:16] if pyc in zo.NameToInfo else b""
        if head[:4] != magic or struct.unpack("<I", head[4:8])[0] != 1 or head[8:16] != importlib.util.source_hash(
                zo.read(name)):
            bad.append(name)
    check("real IPA: the kit's bytecode is unchecked-hash bytecode of its sources", not bad, bad[:5])
    # the same build compressing everything again, as up to -69
    pack = archive.pack
    archive.pack = lambda src, ipa, reuse=None: pack(src, ipa, None)
    try:
        t, cpu = time.perf_counter(), time.process_time()
        with contextlib.redirect_stdout(io.StringIO()):
            r2 = patch_ipa.patch(IPA, os.path.join(tmp, "slow.ipa"), os.path.join(KIT, "custom"), here=KIT)
        slow, slow_cpu = time.perf_counter() - t, time.process_time() - cpu
    finally:
        archive.pack = pack
    z2 = zipfile.ZipFile(os.path.join(tmp, "slow.ipa"))
    # (bytecode says where it was made, a folder of the build's own; -138: code.pack is bytecode too)
    differ = [n for n in zo.namelist()
              if not n.endswith((".pyc", "BUILD.json", "code.pack")) and zo.getinfo(n).CRC != z2.getinfo(n).CRC]
    check("real IPA: the same files as compressing everything again", sorted(zo.namelist()) == sorted(z2.namelist())
          and not differ, differ[:5])
    print(f"   build: {fast:.1f} s ({fast_cpu:.1f} s CPU) copying unchanged files, {slow:.1f} s "
          f"({slow_cpu:.1f} s CPU) compressing everything again ({r['packed']['copied']} copied, "
          f"{r['packed']['compressed']} compressed; {r2['packed']}); reading every entry back {crc_s:.1f} s")
    check(f"real IPA: the build takes less than half the CPU of compressing everything ({fast_cpu:.1f} s vs "
          f"{slow_cpu:.1f} s)", fast_cpu < slow_cpu / 2, (fast_cpu, slow_cpu))


# ---- kioku_update --------------------------------------------------------------------------
def update_section(tmp: str) -> None:
    cfg = kioku_update.config()
    check("upstream.json: Kioku RWKV's source at its new address", cfg["source"] ==
          "https://github.com/mcgrizzz/kioku-rwkv/releases/download/rwkv-latest/apps.json"
          and cfg["bundle_id"] == "io.ankidesk.kioku", cfg)
    v19 = {"version": "26.11", "buildVersion": "19", "date": "2026-12-17T16:47:04+00:00",
           "downloadURL": "https://github.com/x/rwkv-latest/Kioku-RWKV.ipa"}
    state = {"upstream_url": v19["downloadURL"], "upstream_sha256": None, "upstream_build": "19",
             "upstream_date": v19["date"]}
    check("upstream: the same build is the same", kioku_update._same_upstream(state, v19))
    check("upstream: a new build in a source without sha256 is new (same URL)",
          not kioku_update._same_upstream(state, dict(v19, buildVersion="20", date="2026-12-21T00:00:00+00:00")))
    old_state = {"upstream_url": v19["downloadURL"], "upstream_sha256": "aa"}
    check("upstream: a state.json from before -70 (sha256 only) isn't taken for a new build",
          kioku_update._same_upstream(old_state, dict(v19, sha256="aa"))
          and not kioku_update._same_upstream(old_state, dict(v19, sha256="bb")))

    up = {"source": {"name": "Kioku RWKV"}, "app": {"name": "Kioku RWKV", "bundleIdentifier": "io.ankidesk.kioku"},
          "version": dict(v19, sha256="aa", localizedDescription="Anki 26.11b1+fsrs7.build.126.")}
    work = os.path.join(tmp, "work")
    kioku_update.WORK, kioku_update.OUT = work, os.path.join(work, "out")
    kioku_update.upstream_latest = lambda cfg: json.loads(json.dumps(up))
    fp = kioku_update.kit_fingerprint(KIT)
    held = {"upstream_url": v19["downloadURL"], "upstream_sha256": "aa", "upstream_build": "19",
            "upstream_date": v19["date"], "kit": fp, "built": "19.70.4", "published": False}
    outputs = os.path.join(tmp, "gh_out")

    def decide(state: dict, event: str) -> dict:
        open(outputs, "w").close()
        os.environ.update(GITHUB_OUTPUT=outputs, GITHUB_EVENT_NAME=event)
        kioku_update.state_published = lambda: state
        with contextlib.redirect_stdout(io.StringIO()):
            kioku_update.cmd_check(types.SimpleNamespace(force=False))
        with open(outputs) as f:
            return dict(line.strip().split("=", 1) for line in f if "=" in line)

    check("check: a held-back build isn't built again every 6 hours", decide(held, "schedule")["build"] == "no")
    d = decide(held, "workflow_dispatch")
    check("check: Run workflow on a held-back build builds it again (to publish it anyway)",
          d["build"] == "yes" and "held back" in d["reason"], d)
    check("check: Run workflow with nothing new and nothing held back: no build",
          decide(dict(held, published=True), "workflow_dispatch")["build"] == "no")

    # the kit's fingerprint: what goes into the IPA (Finder's files don't)
    kit = os.path.join(tmp, "kit")
    for top in kioku_update.KIT_PATHS:
        src = os.path.join(KIT, top)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(kit, top), ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(src, os.path.join(kit, top))
    same = kioku_update.kit_fingerprint(kit) == fp
    for junk in ("custom/.DS_Store", "appicons/._AnkiIcon40x40@2x.png"):
        open(os.path.join(kit, junk), "wb").write(b"\0\5\26\7")
    finder = kioku_update.kit_fingerprint(kit) == fp
    with open(os.path.join(kit, "custom", "core", "compat.py"), "a") as f:
        f.write("\n")
    check("kit fingerprint: Finder's files don't change it, a kit file does",
          same and finder and kioku_update.kit_fingerprint(kit) != fp)

    passed = run.passed  # (-135: every test is run by run.py on GitHub too, so the rule moved there)
    check("tests: exit 0 passes", passed(0, ""))
    check("tests: the crash at exit after a passing result passes (t42: ok, OK, 57/57, 55 of 55 checks)",
          all(passed(c, t) for c, t in ((-11, "55 of 55 checks\nt42: ok\n"), (139, "hooks registered\nOK\n"),
                                        (-11, "57/57 checks passed\n"), (-11, "ok a\n21 of 21 checks passed\n"))))
    check("tests: a crash with a FAIL line, without a result, or mid-way fails",
          not any(passed(c, t) for c, t in ((-11, "FAIL x\n20 of 21 checks\n"), (-11, "ok a\n"),
                                             (-11, "55 of 56 checks\n"), (1, "t42: ok\n"), (-6, "OK\n"))))

    # publish without test results: held back
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(kioku_update.OUT)
    ipa = os.path.join(kioku_update.OUT, kioku_update.IPA_NAME)
    stock_ipa(ipa)
    report = {"kioku": "26.11", "kioku_build": "19", "kit": "2026.12.20-70", "bundle_version": "19.70.5",
              "bundle_id": "io.ankidesk.kioku", "anki": "26.11b1+fsrs7", "anki_hash": "98489228",
              "built": "2026-12-20T06:00:00+00:00", "moved": [], "fastpb": "compiled protobuf 7.36.2 added",
              "bytecode": "bytecode for 1 modules", "size": os.path.getsize(ipa), "sha256": ipa_kit.sha256(ipa),
              "kit_fingerprint": fp}
    kioku_update.save("upstream.json", up)
    kioku_update.save("report.json", report)
    ghbin = os.path.join(tmp, "ghbin")
    os.makedirs(ghbin, exist_ok=True)
    calls_file = os.path.join(ghbin, "calls.jsonl")
    with open(os.path.join(ghbin, "gh"), "w") as f:
        f.write(f"""#!{sys.executable}
import json, sys
with open({calls_file!r}, "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\\n")
if sys.argv[1:3] == ["release", "view"]:
    sys.exit(1)
if sys.argv[1:3] in (["release", "list"], ["issue", "list"]):
    print("[]")
""")
    os.chmod(os.path.join(ghbin, "gh"), 0o755)
    os.environ["PATH"] = ghbin + os.pathsep + os.environ["PATH"]
    os.environ["GITHUB_REPOSITORY"] = "me/kioku-phone"
    os.environ.pop("PUBLISH_ANYWAY", None)

    def publish() -> list:
        if os.path.exists(calls_file):
            os.remove(calls_file)
        with contextlib.redirect_stdout(io.StringIO()):
            kioku_update.cmd_publish(types.SimpleNamespace(dry_run=None))
        with open(calls_file) as f:
            return [json.loads(line) for line in f]

    calls = publish()
    create = [c for c in calls if c[:3] == ["release", "create", "kioku-19.70.5"]]
    check("publish: no test results (the test step didn't run): held back, an issue says why",
          create and "--prerelease" in create[0] and any(c[:2] == ["issue", "create"] for c in calls)
          and not any(a.endswith("apps.json") for c in calls if c[:2] == ["release", "upload"] for a in c), calls)
    kioku_update.save("tests.json", {"passed": [], "failed": [], "env": "stock Anki 26.11b1 engine"})
    calls = publish()
    check("publish: no test ran: held back", any("--prerelease" in c for c in calls if c[:2] == ["release", "create"]))
    kioku_update.save("tests.json", {"passed": ["t42.py"], "failed": [], "env": "stock Anki 26.11b1 engine"})
    calls = publish()
    upload = [c for c in calls if c[:3] == ["release", "upload", "source"]]
    check("publish: tests passed: the source offers it (state.json records the build and date)",
          upload and any(a.endswith("apps.json") for a in upload[0]), calls)
    os.environ.pop("GITHUB_REPOSITORY")

    # the tests that hold a build back whatever the build before did (-135: the workflow runs all the others too): there,
    # and runnable with Qt offscreen alone (no browser, whose fault it could be)
    missing = [t for t in kioku_update.ESSENTIAL if not os.path.isfile(os.path.join(HERE, f"{t}.py"))]
    browser = [t for t in kioku_update.ESSENTIAL if t not in missing
               and "playwright" in open(os.path.join(HERE, f"{t}.py"), encoding="utf-8").read()]
    check("essential tests: each in test/, none needs a browser", not missing and not browser, (missing, browser))
    yml = open(os.path.join(KIT, ".github", "workflows", "build.yml"), encoding="utf-8").read()
    steps = set(re.findall(r"tools/kioku_update\.py (\w+)", yml))
    subs = {"check", "fetch", "build", "test", "publish", "local"}
    check("build.yml: its steps are the tool's commands; a push builds when a kit file changes",
          steps and steps <= subs and all(p.split("/")[0] in yml for p in kioku_update.KIT_PATHS)
          and "publish_anyway" in yml and "PUBLISH_ANYWAY" in yml, steps)


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        checks_section()
        for name, section in (("pack", pack_section), ("patch", patch_section), ("real", real_section),
                              ("update", update_section)):
            os.makedirs(os.path.join(tmp, name))
            section(os.path.join(tmp, name))
    print(f"{N[0] - len(FAILS)} of {N[0]} passed")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":  # (compileall's workers start this file again in their own processes)
    main()
