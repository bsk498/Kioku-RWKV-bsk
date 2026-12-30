"""-42: the start guard (safestart), the build number and BUILD.json (patch_ipa.py),
the update tool's decisions, source and publishing (tools/kioku_update.py, with a
stand-in `gh`), and the wide-screen column. Needs KIOKU_APP and KIOKU_REAL."""
import contextlib
import io
import json
import os
import plistlib
import shutil
import stat
import subprocess
import sys
import tempfile
import types
import zipfile

import paths

paths.fakes(real_aqt=True)
import anki.lang

anki.lang.set_lang("en_US")
import aqt
from aqt.qt import QApplication, Qt
from PyQt6.QtTest import QTest

app = QApplication.instance() or QApplication(["t42"])
from kioku import custom
import kioku.custom.core.start  # noqa: E402
from kioku.custom.core import safestart

KIT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, KIT)
sys.path.insert(0, os.path.join(KIT, "tools"))
import patch_ipa
from tools.ipa import hooks, infoplist, kit as ipa_kit  # noqa: E402
import kioku_update
import compileall

# (one process: compileall's worker pool would start this script again in its children)
_compile_dir = compileall.compile_dir
compileall.compile_dir = lambda *a, **k: _compile_dir(*a, **{**k, "workers": 1})

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    if not ok:
        FAILS.append(name)
        print("FAIL", name, detail)


# ---- the start guard ---------------------------------------------------------------------
docs = tempfile.mkdtemp()
build = os.path.join(safestart.assets.KIT, "BUILD.json")
assert not os.path.exists(build), "a BUILD.json in the kit folder (only patch_ipa.py writes one into an app)"


def write_build(number):
    with open(build, "w") as f:
        json.dump({"bundle_version": number, "anki_hash": "b9fa84c8", "kioku": "26.11", "kioku_build": "18",
                   "anki": "26.11b1+fsrs7"}, f)


def start():
    safestart._off = ""
    safestart._settled = False
    return safestart.begin(docs)


def state():
    with open(os.path.join(docs, safestart.STATE)) as f:
        return json.load(f)


try:
    write_build("18.42.1")
    check("first start of a build: on, counted", start() == "" and state()["unfinished"] == 1)
    check("second start that didn't finish: on, counted", start() == "" and state()["unfinished"] == 2)
    off = start()
    check("third start after two that didn't finish: off", off.startswith("Kioku didn't finish starting 2 times"), off)
    check("the reason names the build", "18.42.1" in off and "26.11b1" in off, off)
    check("off is kept", start() == off and state()["off"] == off)
    safestart.turn_on_next_start()
    check("turned on again: on at the next start", start() == "" and state()["unfinished"] == 1)
    safestart.settled()
    check("a start that finished proves the build", state()["proven"] is True and state()["unfinished"] == 0)
    check("a proven build is never switched off", all(start() == "" for _ in range(6)))
    write_build("19.42.2")
    check("a new build is counted again", start() == "" and state()["unfinished"] == 1 and not state()["proven"])
    start()
    check("…and switched off after two starts that didn't finish", start() != "")
    write_build("19.42.3")
    check("a newer build tries again on its own", start() == "")
    open(os.path.join(docs, safestart.KIOKU_REQUEST), "w").close()
    before = state()["unfinished"]
    check("Kioku's Start in Safe Mode: off for that start", start() == "Kioku was started in safe mode")
    check("…not counted, not kept", state()["unfinished"] == before and not state().get("off"))
    os.remove(os.path.join(docs, safestart.KIOKU_REQUEST))
    check("…and on again at the next start", start() == "")
    check("status says what it is doing", "counted" in safestart.status(), safestart.status())
    # the profile is open: the app in front, or (an ordinary start on iOS) not yet, or in the background
    States, active, settle_ms = Qt.ApplicationState, safestart._app_active, safestart.SETTLE_MS
    safestart.SETTLE_MS = 300

    def opened(number):
        write_build(number)
        start()
        with contextlib.suppress(TypeError):  # (none yet)
            app.applicationStateChanged.disconnect()  # (what the start before listens with)
        safestart._profile_opened()

    try:
        for name, front in (("in front", True), ("not in front yet", False)):
            safestart._app_active = lambda front=front: front
            opened(f"19.42.{4 if front else 5}")
            if not front:
                app.applicationStateChanged.emit(States.ApplicationInactive)
                app.applicationStateChanged.emit(States.ApplicationActive)
            QTest.qWait(100)
            check(f"{name} as the profile opens: a start that ends now still counts against the build",
                  state()["proven"] is False and state()["unfinished"] == 1, state())
            QTest.qWait(400)
            check("... and not once SETTLE_MS are over", state()["proven"] is True and state()["unfinished"] == 0, state())
            opened(f"19.42.{6 if front else 7}")
            if not front:
                app.applicationStateChanged.emit(States.ApplicationActive)
            app.applicationStateChanged.emit(States.ApplicationInactive)
            check("... nor once the person has left it", state()["proven"] is True, state())
    finally:
        safestart._app_active, safestart.SETTLE_MS = active, settle_ms
    write_build("19.42.3")
    info = safestart.build_info()
    check("build_info reads BUILD.json", info["bundle_version"] == "19.42.3" and info["kit_running"] == custom.VERSION)

    # apply(): while off only the question and compiled protobuf's start count install
    import importlib

    names = ["profiling", "speed", "fastpb", "touch", "padinput", "gamepadlook", "battery", "recover", "pace",
             "dbreads", "heatmap", "rwkvcores", "rwkvstate", "limitlabel", "barpages", "strip", "bottombar", "deckbar", "topbar",
             "batteryicon", "pagelook", "undotoast", "autosync", "gestures", "uikit", "landscape", "scrolling", "settings_ui", "menus",
             "navbar", "addonsui", "ankiwindows", "appicon", "cardtext", "moremenu"]
    WHERE = {n.rpartition(".")[2]: n for n in (*custom.core.start.FEATURES, "core.safestart")}
    calls = []
    saved = {}
    for name in names + ["safestart"]:
        mod = importlib.import_module(f"kioku.custom.{WHERE[name]}")
        saved[name] = mod.install
        mod.install = (lambda n: (lambda *a, **k: calls.append((n, k))))(name)
    begin = safestart.begin
    try:
        safestart.begin = lambda *a, **k: "Kioku didn't finish starting 2 times in a row with this build"
        custom.core.start._off = None  # (a start of its own)
        custom.apply()
        check("off: nothing of the kit installs but the question and fastpb's start count",
              sorted(n for n, _ in calls) == ["fastpb", "safestart"] and ("safestart", {"off": True}) in calls, calls)
        calls.clear()
        safestart.begin = lambda *a, **k: ""
        custom.core.start._off = None
        custom.apply()
        installed = [n for n, _ in calls]
        check("on: every feature installs, then the guard's finish hook",
              installed[:-1] == names and calls[-1] == ("safestart", {"off": False}), installed)
    finally:
        safestart.begin = begin
        for name, fn in saved.items():
            importlib.import_module(f"kioku.custom.{WHERE[name]}").install = fn
finally:
    if os.path.exists(build):
        os.remove(build)

# ---- patch_ipa: build number, BUILD.json, bytecode with another Python ----------------------
tmp = tempfile.mkdtemp()


def fake_ipa(path, python="3.13", build_number="18", privacy=True):
    info = {"CFBundleIdentifier": "io.ankidesk.kioku", "CFBundleShortVersionString": "26.11",
            "CFBundleVersion": build_number, "MinimumOSVersion": "17.0", "CFBundleExecutable": "Kioku"}
    if privacy:
        info["NSMicrophoneUsageDescription"] = "Add-ons can record your voice."
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("Payload/Kioku.app/Info.plist", plistlib.dumps(info, fmt=plistlib.FMT_BINARY))
        z.writestr("Payload/Kioku.app/app/kioku/__main__.py",
                   "import traceback\nDOCUMENTS = ''\ndef _setup_environment():\n    pass\n\n"
                   "def main():\n    _setup_environment()\n    patches.apply()\n")
        z.writestr("Payload/Kioku.app/app_packages/anki/buildinfo.py",
                   "version = '26.12+fsrs7'\nbuildhash = 'abcdef12'\n")
        z.writestr(f"Payload/Kioku.app/python/lib/python{python}/os_stub.py", "x = 1\n")


def read_plist(ipa):
    with zipfile.ZipFile(ipa) as z:
        return plistlib.loads(z.read("Payload/Kioku.app/Info.plist"))


src = os.path.join(tmp, "Kioku.ipa")
fake_ipa(src)
out1 = os.path.join(tmp, "out1.ipa")
r = patch_ipa.patch(src, out1, os.path.join(KIT, "custom"), seq=0, here=KIT)
kit_n = ipa_kit.number(os.path.join(KIT, "custom"))
check("kit number from VERSION", kit_n == int(custom.VERSION.rsplit("-", 1)[1]), kit_n)
p1 = read_plist(out1)
check("build number <Kioku build>.<kit>.<seq>", p1["CFBundleVersion"] == f"18.{kit_n}.0" and r["bundle_version"] == f"18.{kit_n}.0",
      p1["CFBundleVersion"])
check("Kioku's own build and version kept", p1[infoplist.BASE_KEY] == "18" and p1[infoplist.BASE_VERSION_KEY] == "26.11" and r["kioku"] == "26.11")
check("version <Kioku's>.<its build and the kit in one>, higher with each kit", p1["CFBundleShortVersionString"] == f"26.11.{18000 + kit_n}",
      p1["CFBundleShortVersionString"])
out2 = os.path.join(tmp, "out2.ipa")
r2 = patch_ipa.patch(out1, out2, os.path.join(KIT, "custom"), seq=7, here=KIT)
p2 = read_plist(out2)
check("patching a patched IPA again starts from Kioku's build and version", (p2["CFBundleVersion"], p2["CFBundleShortVersionString"], r2["kioku"])
      == (f"18.{kit_n}.7", f"26.11.{18000 + kit_n}", "26.11"), p2)
with zipfile.ZipFile(out2) as z:
    names = z.namelist()
    built = json.loads(z.read("Payload/Kioku.app/app/kioku/custom/BUILD.json"))
    main_py = z.read("Payload/Kioku.app/app/kioku/__main__.py").decode()
check("BUILD.json in the app", built["bundle_version"] == f"18.{kit_n}.7" and built["anki"] == "26.12+fsrs7"
      and built["anki_hash"] == "abcdef12" and built["kit"] == custom.VERSION, built)
check("BUILD.json lists what moved", isinstance(built["moved"], list) and built["moved"], len(built["moved"]))
check("one hook, also after a second patch", main_py.count(hooks.HOOK_MARK) == 1)
check("report: size and sha256 of the IPA", r2["size"] == os.path.getsize(out2) and r2["sha256"] == ipa_kit.sha256(out2))
check("bytecode made with this Python (3.13)", r["bytecode"].startswith("bytecode for") and
      any(n.endswith(".pyc") for n in names), r["bytecode"])
fake_ipa(src, python="3.99")
r3 = patch_ipa.patch(src, os.path.join(tmp, "o3.ipa"), os.path.join(KIT, "custom"), here=KIT)
check("another Python's app, none on the PATH: bytecode skipped, says why",
      "skipped" in r3["bytecode"] and "python3.99" in r3["bytecode"], r3["bytecode"])
shim = tempfile.mkdtemp()
with open(os.path.join(shim, "python3.99"), "w") as f:
    f.write(f"#!/bin/sh\nexec {sys.executable} \"$@\"\n")
os.chmod(os.path.join(shim, "python3.99"), 0o755)
os.environ["PATH"] = shim + os.pathsep + os.environ["PATH"]
r4 = patch_ipa.patch(src, os.path.join(tmp, "o4.ipa"), os.path.join(KIT, "custom"), here=KIT)
check("…python3.99 on the PATH: bytecode made with it", r4["bytecode"].startswith("bytecode for") and "python3.99" in r4["bytecode"],
      r4["bytecode"])
cli = subprocess.run([sys.executable, os.path.join(KIT, "patch_ipa.py"), src, "-o", os.path.join(tmp, "o5.ipa"),
                      "--seq", "3", "--report", os.path.join(tmp, "r5.json"), "--strict"],
                     cwd=KIT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
check("command line: --strict fails when patch points moved, after writing",
      cli.returncode == 1 and os.path.exists(os.path.join(tmp, "o5.ipa")) and os.path.exists(os.path.join(tmp, "r5.json")),
      cli.stdout[-400:])

# ---- kioku_update: decisions, the source, publishing ---------------------------------------
up = {"source": {"name": "Kioku RWKV", "iconURL": "https://x/icon.png"},
      "app": {"name": "Kioku RWKV", "bundleIdentifier": "io.ankidesk.kioku", "tintColor": "#2557D6",
              "appPermissions": {"entitlements": [], "privacy": {}}},
      "version": {"version": "26.11", "buildVersion": "18", "downloadURL": "https://up/Kioku.ipa",
                  "sha256": "aa", "localizedDescription": "Anki 26.11b1+fsrs7.build.124.\n\nMore."}}
kioku_update.upstream_latest = lambda cfg: json.loads(json.dumps(up))
work = tempfile.mkdtemp()
kioku_update.WORK = work
kioku_update.OUT = os.path.join(work, "out")
fp = kioku_update.kit_fingerprint(KIT)
outputs = os.path.join(work, "gh_out")


def decide(state, force=False):
    open(outputs, "w").close()
    os.environ["GITHUB_OUTPUT"] = outputs
    kioku_update.state_published = lambda: state
    kioku_update.cmd_check(types.SimpleNamespace(force=force))
    with open(outputs) as f:
        return dict(line.strip().split("=", 1) for line in f if "=" in line)


same = {"upstream_url": "https://up/Kioku.ipa", "upstream_sha256": "aa", "kit": fp}
check("nothing new: no build", decide(same)["build"] == "no")
check("new upstream build: build", decide(dict(same, upstream_sha256="bb"))["build"] == "yes")
check("kit changed: build", "kit changed" in decide(dict(same, kit="0"))["reason"])
check("first run: build", decide({})["build"] == "yes")
check("asked for: build", decide(same, force=True)["build"] == "yes")
check("kit fingerprint ignores bytecode and BUILD.json", kioku_update.kit_fingerprint(KIT) == fp)

# publish with a stand-in gh
os.makedirs(kioku_update.OUT, exist_ok=True)
fake_ipa(src)
ipa_out = os.path.join(kioku_update.OUT, kioku_update.IPA_NAME)
report = patch_ipa.patch(src, ipa_out, os.path.join(KIT, "custom"), seq=9, here=KIT)
report["moved"] = []
report["kit_fingerprint"] = fp
kioku_update.save("upstream.json", up)
kioku_update.save("report.json", report)
kioku_update.save("tests.json", {"passed": ["t42.py"], "failed": [], "env": "stock Anki 26.11b1 engine"})
info = kioku_update._ipa_info(ipa_out)
source = kioku_update.source_json(up, report, info, "https://github.com/me/k/releases/download/t/x.ipa", "me")
v = source["apps"][0]["versions"][0]
check("source: version and buildVersion are the IPA's own",
      v["version"] == info["CFBundleShortVersionString"] and v["buildVersion"] == info["CFBundleVersion"] == f"18.{kit_n}.9", v)
check("source: size and sha256 of the IPA", v["size"] == os.path.getsize(ipa_out) and v["sha256"] == ipa_kit.sha256(ipa_out))
check("source: the IPA's usage descriptions as its privacy permissions",
      source["apps"][0]["appPermissions"]["privacy"] == {"NSMicrophoneUsageDescription": "Add-ons can record your voice."})
check("source: same app id as Kioku (an update, collection kept)", source["apps"][0]["bundleIdentifier"] == "io.ankidesk.kioku")
check("source: its own identifier", source["identifier"].startswith("io.ankidesk.kioku.phonelayout."))
check("source: minOSVersion from the IPA", v["minOSVersion"] == "17.0")

ghbin = tempfile.mkdtemp()
calls_file = os.path.join(ghbin, "calls.jsonl")
with open(os.path.join(ghbin, "gh"), "w") as f:
    f.write(f"""#!{sys.executable}
import json, sys
with open({calls_file!r}, "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\\n")
args = sys.argv[1:]
if args[:2] == ["release", "view"]:
    sys.exit(1)  # no source release yet
if args[:2] == ["release", "list"]:
    print(json.dumps([{{"tagName": "kioku-18.41.%d" % i, "createdAt": "2026-12-%02dT00:00:00Z" % (i + 1)}} for i in range(5)]))
if args[:2] == ["issue", "list"]:
    print("[]")
""")
os.chmod(os.path.join(ghbin, "gh"), 0o755)
os.environ["PATH"] = ghbin + os.pathsep + os.environ["PATH"]
os.environ["GITHUB_REPOSITORY"] = "me/kioku-phone"
os.environ.pop("PUBLISH_ANYWAY", None)


def gh_calls():
    with open(calls_file) as f:
        return [json.loads(line) for line in f]


kioku_update.cmd_publish(types.SimpleNamespace(dry_run=None))
calls = gh_calls()
tag = f"kioku-18.{kit_n}.9"
create = [c for c in calls if c[:3] == ["release", "create", tag]]
check("publish: a release with the IPA", create and ipa_out in create[0] and "--prerelease" not in create[0], calls)
check("publish: the source release made when missing", any(c[:3] == ["release", "create", "source"] for c in calls))
upload = [c for c in calls if c[:3] == ["release", "upload", "source"]]
check("publish: apps.json and then state.json uploaded", [os.path.basename(c[3]) for c in upload] == ["apps.json", "state.json"], upload)
deleted = [c[2] for c in calls if c[:2] == ["release", "delete"] and c[2] != tag]
check("publish: older builds pruned, the newest kept", sorted(deleted) == ["kioku-18.41.0", "kioku-18.41.1"], deleted)
check("publish: no issue when all is well", not any(c[:2] == ["issue", "create"] for c in calls))

os.remove(calls_file)
report["moved"] = ["app_packages/aqt/reviewer.py: 'def _bottomHTML(' not found (answer bar)"]
kioku_update.save("report.json", report)
kioku_update.cmd_publish(types.SimpleNamespace(dry_run=None))
calls = gh_calls()
create = [c for c in calls if c[:3] == ["release", "create", tag]]
upload = [c for c in calls if c[:3] == ["release", "upload", "source"]]
check("held back: a pre-release", create and "--prerelease" in create[0], create)
check("held back: the source keeps the build before (only state.json)",
      [os.path.basename(c[3]) for c in upload] == ["state.json"], upload)
issue = [c for c in calls if c[:2] == ["issue", "create"]]
check("held back: an issue says why", issue and "_bottomHTML" in issue[0][issue[0].index("--body") + 1], issue)
os.remove(calls_file)
os.environ["PUBLISH_ANYWAY"] = "true"
kioku_update.cmd_publish(types.SimpleNamespace(dry_run=None))
upload = [c for c in gh_calls() if c[:3] == ["release", "upload", "source"]]
check("publish anyway: the source offers it", upload and any(a.endswith("apps.json") for a in upload[0]))
os.environ.pop("PUBLISH_ANYWAY")
dry = os.path.join(work, "dry")
report["moved"] = []
kioku_update.save("report.json", report)
kioku_update.cmd_publish(types.SimpleNamespace(dry_run=dry))
check("dry run writes the files", all(os.path.exists(os.path.join(dry, n)) for n in ("apps.json", "state.json", "notes.md")))

# ---- the wide-screen column ----------------------------------------------------------------
from kioku.custom.ui import cards, controls, look
from aqt.qt import QSpinBox, Qt

page = cards.Page("Test")
check("pages at most the readable width, centred", page.scroll.widget().maximumWidth() == look.READABLE + 2 * look.INSET
      and bool(page.scroll.alignment() & Qt.AlignmentFlag.AlignHCenter))
spin = QSpinBox()
spin.setMaximumWidth(170)
holder = controls.stepper_for(spin)  # (the holder owns the spin box)
check("Anki's spin boxes uncapped (value not cut off on wide screens)", spin.maximumWidth() > 10000)

print(f"{N[0] - len(FAILS)} of {N[0]} checks")
if FAILS:
    sys.exit("t42: FAILED: " + ", ".join(FAILS))
print("t42: ok")
