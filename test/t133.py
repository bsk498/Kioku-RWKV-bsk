"""-133: what others need to use the app. A version of its own for each build, the source the stores read, the install page
and the README, and a controller held upright in a new install.

    python3 t133.py
"""
from __future__ import annotations

import json
import os
import plistlib
import re
import sys
import tempfile
import types
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
sys.path[:0] = [HERE, KIT, os.path.join(KIT, "tools")]
import kioku_update  # noqa: E402
from tools.ipa import infoplist, kit as ipa_kit  # noqa: E402

FAILS, N = [], [0]


def check(what, ok, got=None):  # noqa: ANN001
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + what + ("" if ok or got is None else f"  {got!r}"[:400]))
    if not ok:
        FAILS.append(what)


def read(*name: str) -> str:
    with open(os.path.join(KIT, *name), encoding="utf-8") as f:
        return f.read()


# --- the version ------------------------------------------------------------------------------------
number = ipa_kit.number(os.path.join(KIT, "custom"))


def stamped(info: dict, seq: int = 0) -> tuple[dict, dict]:
    with tempfile.TemporaryDirectory() as app:
        with open(os.path.join(app, "Info.plist"), "wb") as f:
            plistlib.dump(info, f)
        said = infoplist.stamp_version(app, os.path.join(KIT, "custom"), seq)
        with open(os.path.join(app, "Info.plist"), "rb") as f:
            return said, plistlib.load(f)


def newer(a: str, b: str) -> bool:
    """BariStore's rule (baristore/store.py): the version's numbers alone."""
    return [int(n) for n in re.findall(r"\d+", a)] > [int(n) for n in re.findall(r"\d+", b)]


said, now = stamped({"CFBundleShortVersionString": "26.11", "CFBundleVersion": "19"})
version = now["CFBundleShortVersionString"]
check("a version of its own, three numbers as iOS wants them", version == f"26.11.{19000 + number}", version)
check("... higher than what every build said before", newer(version, "26.11"))
check("... and Kioku's own still known", said["kioku"] == "26.11" and said["kioku_build"] == "19", said)
again, twice = stamped(now, seq=4)
check("an IPA patched again: the same version, not one on top of the other",
      twice["CFBundleShortVersionString"] == version and again["kioku"] == "26.11" and twice["CFBundleVersion"] == f"19.{number}.4", twice)
check("a new Kioku build: higher", newer(stamped({"CFBundleShortVersionString": "26.11", "CFBundleVersion": "20"})[1]["CFBundleShortVersionString"], version))
check("a new Anki: higher", newer(stamped({"CFBundleShortVersionString": "26.12", "CFBundleVersion": "1"})[1]["CFBundleShortVersionString"], version))
for odd in ("26", "26.11.2", "27.1"):
    got = stamped({"CFBundleShortVersionString": odd, "CFBundleVersion": "19"})[1]["CFBundleShortVersionString"]
    check(f"Kioku {odd}: three numbers, higher than it", re.fullmatch(r"\d+\.\d+\.\d+", got) is not None and newer(got, odd), got)
check("a build that isn't a number does no harm", stamped({"CFBundleShortVersionString": "26.11", "CFBundleVersion": "b9"})[0]["bundle_version"] == f"0.{number}.0")

# --- the source --------------------------------------------------------------------------------------
os.environ["GITHUB_REPOSITORY"] = "Someone/kioku-fork"
up = {"source": {}, "app": {"developerName": "Kioku"}, "version": {"localizedDescription": "Anki 26.11.\n\nMore."}}
report = {"kioku": "26.11", "kioku_build": "19", "kit": "x", "bundle_version": f"19.{number}.7", "bundle_id": "io.ankidesk.kioku", "anki": "26.11",
          "anki_hash": "ab", "moved": [], "fastpb": "p", "bytecode": "b", "built": "2026-12-30T10:00:00Z", "size": 5, "sha256": "ff"}
source = kioku_update.source_json(up, report, {**now, "NSCameraUsageDescription": "x"}, "https://x/y.ipa", "Someone")
app = source["apps"][0]
check("the source offers the IPA's own version", app["versions"][0]["version"] == version, app["versions"][0])
check("... under the repository it is in, a fork's too", source["sourceURL"] == "https://github.com/Someone/kioku-fork/releases/download/source/apps.json"
      and source["website"] == "https://someone.github.io/kioku-fork/" and "Someone/kioku-fork" in source["iconURL"], source)
pictures = [urllib.parse.urlsplit(u).path.split("/main/")[1] for u in [*app["screenshots"], app["iconURL"]]]
check("its pictures are in the repository", len(pictures) >= 5 and all(os.path.isfile(os.path.join(KIT, p)) for p in pictures), pictures)
notes = app["versions"][0]["localizedDescription"]
first = re.search(r"^- (?:\*\*)?([^*\n]{8,40})", read("CHANGELOG.md"), re.M)
check("the notes begin with what changed in this build", first is not None and first[1] in notes and notes.index(first[1]) < notes.index("Kioku 26.11"), notes[:200])
check("... as plain text, without Markdown's marks", not re.search(r"\*\*|`|\]\(", notes.split("Kioku 26.11")[0]), notes[:300])
with tempfile.TemporaryDirectory() as tmp:
    with open(os.path.join(tmp, "CHANGELOG.md"), "w", encoding="utf-8") as f:
        f.write("# Changelog\n\n## -9 (2026)\n\nLess work,\nin two lines.\n\n### Fixed\n\n- **One** [page](https://x)\n  that runs on\n- two\n\n## -8\n\n- old\n")
    got = kioku_update.whats_new(tmp)
check("an entry's paragraph and its points are one line each", got == "Less work,\nin two lines.".replace("\n", " ") + "\n\nFixed\n\n- One page that runs on\n- two", got)
newest = re.search(r"^## -(\d+)", read("CHANGELOG.md"), re.M)
check("... and are this build's", newest is not None and int(newest[1]) == number, newest and newest[1])
os.environ["GITHUB_REPOSITORY"] = ""
check("without a repository (local) nothing points to one", "github.com//" not in json.dumps(kioku_update.source_json(up, report, now, "x.ipa", "")))

# --- publishing: what is asked of GitHub, with a stand-in gh ---------------------------------------------------
calls: list[tuple] = []
releases: object = []
stored: dict = {}


def fake_gh(*args, check=True, capture=True):  # noqa: ANN001, ANN002, ANN201
    calls.append(args)
    if args[0] == "api":
        if isinstance(releases, str):
            raise SystemExit(releases)
        return json.dumps(releases)
    if args[:2] == ("release", "download"):
        with open(os.path.join(args[args.index("--dir") + 1], "state.json"), "w", encoding="utf-8") as f:
            json.dump(stored, f)
    if args[:2] == ("release", "upload") and args[3].endswith(broken):
        raise SystemExit("upload failed")
    return ""


real_gh, kioku_update.gh, broken = kioku_update.gh, fake_gh, "nothing"
os.environ["GITHUB_REPOSITORY"] = "Someone/kioku-fork"
which, kioku_update.shutil.which = kioku_update.shutil.which, lambda name: "/bin/" + name
check("before the first build: no state", kioku_update.state_published() == {})
releases = [{"tag_name": "source", "assets": [{"name": "apps.json"}]}]
check("... nor with a source that lost it", kioku_update.state_published() == {})
releases = [{"tag_name": "source", "assets": [{"name": "state.json", "state": "starter"}]}]
check("... nor with what a broken upload left of it", kioku_update.state_published() == {})
releases, stored = [{"tag_name": "source", "assets": [{"name": "state.json", "state": "uploaded"}]}], {"built": "19.133.1"}
check("the state of the last build is read", kioku_update.state_published() == stored)
releases = "HTTP 502"
try:
    said = kioku_update.state_published()
except SystemExit as e:
    said = f"stopped: {e}"
check("GitHub doesn't answer: the run stops, no second build of the same app", said == "stopped: HTTP 502", said)
kioku_update.shutil.which = which


def decide(state: dict) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        kioku_update.WORK, out = tmp, os.path.join(tmp, "out")
        open(out, "w").close()
        os.environ.update(GITHUB_OUTPUT=out, GITHUB_EVENT_NAME="push")
        kioku_update.upstream_latest = lambda cfg: {"source": {}, "app": {}, "version": {"downloadURL": "u", "sha256": "a"}}
        kioku_update.state_published = lambda: state
        kioku_update.cmd_check(types.SimpleNamespace(force=False))
        with open(out, encoding="utf-8") as f:
            return dict(line.strip().split("=", 1) for line in f if "=" in line)


same = {"upstream_url": "u", "upstream_sha256": "a", "kit": "other", "published": True}
check("a change under a number the stores offer already waits for the next number", decide({**same, "built": f"19.{number}.4"})["build"] == "no")
check("... a new number is built", decide({**same, "built": f"19.{number - 1}.4"})["build"] == "yes")
check("... and a fix of a build that was held back", decide({**same, "built": f"19.{number}.4", "published": False})["build"] == "yes")
check("... and a new Kioku build in any case", decide({**same, "built": f"19.{number}.4", "upstream_sha256": "b"})["build"] == "yes")

with tempfile.TemporaryDirectory() as tmp:
    kioku_update.WORK = kioku_update.OUT = tmp
    kioku_update._ipa_info = lambda path: now
    thanks = {**up, "version": {"localizedDescription": "- Thanks to @somebody, a@b.example"}}
    for name, data in (("upstream.json", thanks), ("report.json", report), ("tests.json", {"passed": ["a"], "failed": []})):
        kioku_update.save(name, data)
    calls.clear()
    kioku_update.cmd_publish(types.SimpleNamespace(dry_run=None))
    sent = [os.path.basename(c[3]) for c in calls if c[:2] == ("release", "upload")]
    made = next(i for i, c in enumerate(calls) if c[:2] == ("release", "create"))
    check("published: the IPA first, then the source, its state last", sent == ["apps.json", "state.json"]
          and made < min(i for i, c in enumerate(calls) if c[:2] == ("release", "upload")), calls)
    gone = [i for i, c in enumerate(calls) if c[:2] == ("release", "delete-asset") and c[3] == "state.json"]
    check("... and the old state is gone before that", gone and gone[0] < min(i for i, c in enumerate(calls) if c[:2] == ("release", "upload")), calls)
    broken = "apps.json"
    calls.clear()
    try:
        kioku_update.cmd_publish(types.SimpleNamespace(dry_run=None))
    except SystemExit:
        pass
    check("... a source that couldn't be sent leaves no state, so the next run tries again",
          [os.path.basename(c[3]) for c in calls if c[:2] == ("release", "upload")] == ["apps.json"], calls)
    kioku_update.cmd_publish(types.SimpleNamespace(dry_run=tmp))
    with open(os.path.join(tmp, "notes.md"), encoding="utf-8") as f:
        said = f.read()
    check("the notes thank people without calling them here", "Thanks to somebody, a@b.example" in said, said[-200:])

# --- the install page and the README ----------------------------------------------------------------------
page, readme = read("docs", "index.html"), read("README.md")
address = "https://github.com/bsk498/kioku-custom-bsk/releases/download/source/apps.json"
quoted = urllib.parse.quote(address, safe="")
links = dict(re.findall(r'id="src-(\w+)" class="[^"]+" href="([^"]+)"', page))
check("the page: a button for each store", links == {
    "bs": f"ashell://baristore%20open%20sourceapp%20{quoted}%20io.ankidesk.kioku", "ss": f"sidestore://source?url={quoted}",
    "as": f"altstore://source?url={quoted}", "lc": f"livecontainer://source?url={quoted}"}, links)
check("the page and the README say the address the tool writes to", address in page and address in readme
      and f"/releases/download/{kioku_update.SOURCE_TAG}/apps.json" in address and f"/latest/download/{kioku_update.IPA_NAME}" in page)
used = [os.path.join("docs", p) for p in re.findall(r'(?:src|href|srcset)="(images/[^"]+)"', page)]
used += [p for p in re.findall(r'(?:src=|href=|\]\()"?((?!https?:|#|mailto:)[\w./-]+)', readme)]
for name in ("BUILDING.md", "ARCHITECTURE.md"):
    used += [os.path.normpath(os.path.join("docs", p)) for p in re.findall(r"\]\((?!https?:|#)([^)#]+)", read("docs", name))]
check("every picture and file they link to is there", len(used) > 20 and not [p for p in used if not os.path.exists(os.path.join(KIT, p))],
      [p for p in used if not os.path.exists(os.path.join(KIT, p))])
check("the license is in the repository", "GNU AFFERO GENERAL PUBLIC LICENSE" in read("LICENSE")[:200])
flow = read(".github", "workflows", "build.yml")
check("the workflow is where GitHub runs it", "schedule:" in flow and "tools/kioku_update.py publish" in flow)

# --- a controller, held upright in a new install -------------------------------------------------------------
import ui39  # noqa: E402

from kioku import custom  # noqa: E402
from kioku.custom import config  # noqa: E402
from kioku.custom.settings import migrate  # noqa: E402

env = ui39.Env()
pm = env.mw.pm
for what, stored, want in (("a new install", {}, False), ("... in which the add-on came first", {"rt_built_in": 5}, False),
                           ("one from before -133", {"bar_style": "classic", "rt_built_in": 5}, True),
                           ("... where it was switched off", {"bar_style": "capsule", "pad_turned": False}, False),
                           ("... where it was switched on", {"bar_style": "capsule", "pad_turned": True}, True)):
    pm.meta[config.KEY] = dict(stored)
    config.save({})
    migrate.run()
    one = config.value("pad_turned")
    migrate.run()  # (the next start)
    check(f"controller, {what}: {'A at the top' if want else 'upright'}, at the next start too", one is want and config.value("pad_turned") is want,
          (one, config.stored_settings()))
config.reset()
migrate.run()
check("after Reset All: upright, also at the next start", config.value("pad_turned") is False, config.stored_settings())
check("nothing else of a new install is changed by that", all(config.value(k) == v for k, v in config.DEFAULTS.items() if k not in ("rt_built_in", "rt_placed")),
      {k: config.value(k) for k, v in config.DEFAULTS.items() if config.value(k) != v})

# --- All Changes off: the way back on -------------------------------------------------------------------------
from kioku.custom.settings import phone as phonepages  # noqa: E402


def rows() -> list[str]:
    from PyQt6.QtWidgets import QDialog, QLabel, QVBoxLayout

    prefs = QDialog(env.mw)
    tab = phonepages.PhoneTab(prefs, None)
    QVBoxLayout(prefs).addWidget(tab.scroll)
    return [w.text() for w in tab.scroll.findChildren(QLabel) if w.text()]


config.save({"enabled": False})
off = rows()
config.save({"enabled": True})
check("All Changes off: its switch is the first row, and there once", "All Changes" in off and off.index("All Changes") < 6
      and off.count("All Changes") == 1, off[:8])
on_rows = rows()
check("... on: where it was", on_rows.count("All Changes") == 1 and on_rows.index("All Changes") > 50, on_rows.index("All Changes"))
check("the version is this build's", custom.VERSION.endswith(f"-{number}"))

print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
