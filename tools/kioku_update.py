#!/usr/bin/env python3
"""Keep the phone layout on the newest Kioku RWKV build.

On a computer (no GitHub account needed):

    python3 tools/kioku_update.py local                 # newest Kioku RWKV + this kit
    python3 tools/kioku_update.py local --ipa Kioku.ipa  # a Kioku IPA you already have

    → out/Kioku-RWKV-custom-<build>.ipa, ready for BariStore, SideStore,
      AltStore or Sideloadly.

On GitHub (.github/workflows/build.yml runs these steps every 6 hours, when
the kit changes on main, and when started by hand):

    check     is there a new Kioku RWKV build, or a changed kit?
    fetch     download it (checked against the sha256 its source gives)
    build     patch_ipa.py: the kit, the hook, the build number
    test      all of the kit's tests against the new build's own Anki code,
              and those that fail against the build offered before
    publish   a release with the IPA; then, if every patch point was found
              and no test holds it back (judge() has the rule), the source
              for BariStore, SideStore, AltStore and LiveContainer
              (releases/download/source/apps.json) offers it as an update.
              Otherwise the IPA is a pre-release and an issue says why; a run
              started by hand builds that combination again (and publishes
              it with "Publish even if…" ticked). With "Only build and test"
              nothing is published.

Upstream is the source Kioku RWKV publishes (tools/upstream.json), or a newer
build of it made here with .github/workflows/base.yml. Nothing here needs more
than the Python standard library and, on GitHub, `gh`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import patch_ipa  # noqa: E402
from tools.ipa import archive as ipa_archive  # noqa: E402
from tools.ipa import kit as ipa_kit  # noqa: E402

WORK = os.path.join(ROOT, "work")
OUT = os.path.join(ROOT, "out")
UPSTREAM_CONFIG = os.path.join(HERE, "upstream.json")
SOURCE_TAG = "source"  # the release that holds apps.json and state.json
RELEASE_PREFIX = "kioku-"
KEEP_RELEASES = 3  # builds that were offered: the newest and the two before
IPA_NAME = "Kioku-RWKV-custom.ipa"
NAME = "Kioku RWKV (bsk)"
SCREENSHOTS = ("decks", "card", "settings", "session", "calibration", "decks-dark")  # of docs/images
# the kit's own files: a change to any of them is a new build
KIT_PATHS = ("custom", "addons", "native", "appicons", "patch_ipa.py", os.path.join("tools", "ipa"))
# these have to pass whatever the build before did: the app's start, RWKV's saved state, the answer bar, this tool
ESSENTIAL = ("t127_core", "t32_real", "t32_apply", "t32_typed", "t40", "t41", "t42")
TEST_LIMIT = 10 * 60  # seconds for one test (the longest takes 5 minutes: some wait by the real clock)
TEST_TOTAL = 25 * 60  # for all of them (not quite 20 minutes on GitHub)
OLDER_TOTAL = 10 * 60  # for those tried again with the build before


# --- small helpers ---------------------------------------------------------------------------


def log(text: str) -> None:
    print(text, flush=True)


ASKED = ("FORCE", "PUBLISH_ANYWAY", "ONLY_TEST")  # what can be ticked in Run workflow; build.yml sets them


def asked(name: str) -> bool:
    return os.environ.get(name, "").lower() in ("1", "true", "yes")


def summary(text: str) -> None:
    """For the page of this run on GitHub."""
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(text + "\n\n")


def output(**values: str) -> None:
    """GitHub step outputs (and a line each in the log)."""
    path = os.environ.get("GITHUB_OUTPUT")
    for k, v in values.items():
        log(f"{k}={v}")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            for k, v in values.items():
                f.write(f"{k}={v}\n")


def config() -> dict:
    with open(UPSTREAM_CONFIG, encoding="utf-8") as f:
        return json.load(f)


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "kioku-update", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def download(url: str, path: str) -> str:
    """To path; returns its sha256."""
    h = hashlib.sha256()
    req = urllib.request.Request(url, headers={"User-Agent": "kioku-update"})
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with urllib.request.urlopen(req, timeout=120) as r, open(path + ".part", "wb") as f:
        while True:
            block = r.read(1 << 20)
            if not block:
                break
            h.update(block)
            f.write(block)
    os.replace(path + ".part", path)
    return h.hexdigest()


def download_checked(v: dict, path: str) -> None:
    """The IPA of a version in the source, to path; not with another sha256 than the source gives, if it gives one."""
    log(f"downloading {v['downloadURL']}")
    digest = download(v["downloadURL"], path)
    if v.get("sha256") and digest != v["sha256"]:
        raise SystemExit(f"sha256 {digest} isn't the source's {v['sha256']}: not used")


def _in_kit(folder: str, name: str) -> bool:
    """Not what is left out of the IPA too."""
    return (
        "__pycache__" not in folder
        and not name.endswith(".pyc")
        and name not in ("BUILD.json", ".DS_Store")
        and not name.startswith("._")
    )


def kit_fingerprint(root: str = ROOT) -> str:
    """One hash over the kit's files (names and contents)."""
    h = hashlib.sha256()
    for top in KIT_PATHS:
        path = os.path.join(root, top)
        files = [os.path.join(d, n) for d, _dirs, names in os.walk(path) for n in names if _in_kit(d, n)]
        for f in sorted(files) or ([path] if os.path.isfile(path) else []):
            h.update(os.path.relpath(f, root).replace(os.sep, "/").encode() + b"\0")
            with open(f, "rb") as fh:
                h.update(fh.read())
    return h.hexdigest()[:16]


def gh(*args: str, check: bool = True, capture: bool = True) -> str:
    result = subprocess.run(
        ["gh", *args], check=False, text=True, stdout=subprocess.PIPE if capture else None, stderr=subprocess.PIPE
    )
    if check and result.returncode != 0:
        raise SystemExit(f"gh {' '.join(args)}: {result.stderr.strip()}")
    return (result.stdout or "").strip() if result.returncode == 0 else ""


def repo() -> str:
    return os.environ.get("GITHUB_REPOSITORY", "")


def save(name: str, data: dict) -> str:
    return write_json(os.path.join(WORK, name), data)


def write_json(path: str, data: dict) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    return path


def load(name: str, default: dict | None = None) -> dict:
    try:
        with open(os.path.join(WORK, name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        if default is not None:
            return default
        raise


# --- upstream --------------------------------------------------------------------------------


def upstream_latest(cfg: dict) -> dict:
    """The newest version of Kioku RWKV that its source offers, or the one that base.yml built here if that is newer
    (the newer Anki first, then the higher build number), with the source's app fields (name, icon, permissions)
    beside it."""
    theirs = _offers(cfg, cfg["source"])
    if "built_here" not in cfg:
        return theirs
    try:
        ours = _offers(cfg, cfg["built_here"])
    except urllib.error.HTTPError as e:
        if e.code != 404:  # (GitHub doesn't say: taking theirs could go back to an older build)
            raise
        return theirs  # nothing was built here
    anki = _anki(ours) and _anki(theirs)  # (a source that doesn't say: the numbers alone)
    return max(ours, theirs, key=lambda up: (_anki(up) if anki else 0, _build(up["version"].get("buildVersion"))))


def _anki(up: dict) -> int:
    """Which build of JSchoreels/anki is in it, 0 if it doesn't say. They count on from one Anki version to the next."""
    named = re.search(r"fsrs7\.build\.(\d+)", up["version"].get("localizedDescription") or "")
    return int(named[1]) if named else 0


def _build(number: str | int | None) -> int:
    """A build number to compare (another source's can be "214.1")."""
    return int(re.match(r"\d*", str(number or ""))[0] or 0)


def _offers(cfg: dict, url: str) -> dict:
    """The newest version in one source."""
    source = fetch_json(url)
    apps = [a for a in source.get("apps", []) if a.get("bundleIdentifier") == cfg["bundle_id"]]
    if not apps:
        raise SystemExit(f"{url}: no app {cfg['bundle_id']}")
    app = apps[0]
    versions = app.get("versions") or []
    if versions:
        latest = versions[0]
    else:  # the old (v1) source format
        latest = {k: app.get(k) for k in ("version", "downloadURL", "size", "localizedDescription")}
        latest["date"] = app.get("versionDate")
    return {
        "source": {k: v for k, v in source.items() if k != "apps"},
        "app": {k: v for k, v in app.items() if k != "versions"},
        "version": latest,
    }


def state_published() -> dict:
    """What the last GitHub build was made from (state.json in the source release), {} before the first. If GitHub
    doesn't say, the run ends here and the next one asks again: a guess would offer the same build once more."""
    if not repo() or not shutil.which("gh"):
        return {}
    release = json.loads(gh("api", f"repos/{repo()}/releases?per_page=100") or "[]")
    # ("starter": what an upload that GitHub broke off leaves, a name without a file)
    assets = [a for r in release if r["tag_name"] == SOURCE_TAG for a in r["assets"] if a.get("state") != "starter"]
    if "state.json" not in (a["name"] for a in assets):
        return {}
    with tempfile.TemporaryDirectory() as tmp:
        gh("release", "download", SOURCE_TAG, "--repo", repo(), "--pattern", "state.json", "--dir", tmp)
        with open(os.path.join(tmp, "state.json"), encoding="utf-8") as f:
            return json.load(f)


# --- steps -----------------------------------------------------------------------------------


def cmd_check(args: argparse.Namespace) -> None:
    cfg = config()
    up = upstream_latest(cfg)
    save("upstream.json", up)
    v = up["version"]
    kit = kit_fingerprint()
    state = state_published()
    save("state.json", state)  # (the test and publish steps go by it too)
    newest = offered(state).get("upstream_build")
    had, has = offered(state).get("anki_build") or 0, _anki(up)
    wanted = asked("FORCE") or asked("ONLY_TEST") or args.force
    if had and not has:  # (the version starts with it: without it the stores would see an older one)
        raise SystemExit(
            'the source doesn\'t say which build of JSchoreels/anki it has ("fsrs7.build.128" in its text)'
        )
    # (as when "base" has lost its file)
    if not wanted and (has if had else 0, _build(v.get("buildVersion"))) < (had, _build(newest)):
        raise SystemExit(
            f"Kioku build {v.get('buildVersion')}{f' with J{has}' if had else ''} is older than "
            f"build {newest}{f' with J{had}' if had else ''}, which the stores offer: "
            "tick 'Build even if nothing changed' to go back"
        )
    reasons = []
    if asked("FORCE") or args.force:
        reasons.append("asked for")
    if asked("ONLY_TEST"):
        reasons.append("only to test it")
    if not _same_upstream(state, v):
        reasons.append(
            f"Kioku {v.get('version')} build {v.get('buildVersion', '?')} ({'new' if state else 'first build'})"
        )
    if state.get("kit") != kit and not (not reasons and _same_number(state)):
        reasons.append("the kit changed" if state else "")
    reasons = [r for r in reasons if r]
    if not reasons and state.get("published") is False and os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
        # "Run workflow" on a build that was held back tries it again (and publishes it
        # with "Publish even if…" ticked, as the issue says)
        reasons.append(f"build {state.get('built', '?')} was held back; run by hand")
    said = "; ".join(reasons) or f"nothing new (Kioku build {v.get('buildVersion', '?')}, kit {kit})"
    output(build="yes" if reasons else "no", reason=said, kit=kit)
    summary(f"{'Building' if reasons else 'No build'}: {said}.")


def _same_number(state: dict) -> bool:
    """Is this kit's number the one the stores offer already? The stores go by it, so a change under the same number
    waits for the commit that raises VERSION (custom/__init__.py)."""
    number = ipa_kit.number(os.path.join(ROOT, "custom"))
    if not state.get("published") or state.get("built", "").split(".")[1:2] != [str(number)]:
        return False
    log(f"::notice::custom/ changed, but -{number} is published already: raise VERSION in custom/__init__.py")
    return True


def _same_upstream(state: dict, v: dict) -> bool:
    """Is v the Kioku build state.json records? Its download URL stays the same
    (rwkv-latest) from build to build, so the sha256 the source gives decides,
    and the build number and date too, for a source without one."""
    return (
        state.get("upstream_url") == v.get("downloadURL")
        and state.get("upstream_sha256") == v.get("sha256")
        and state.get("upstream_build", v.get("buildVersion")) == v.get("buildVersion")
        and state.get("upstream_date", v.get("date")) == v.get("date")
    )


def _app_python(ipa: str) -> str:
    with zipfile.ZipFile(ipa) as z:
        for name in z.namelist():
            parts = name.split("/")
            if len(parts) > 4 and parts[2] == "python" and parts[3] == "lib" and parts[4].startswith("python3."):
                return parts[4][len("python") :]
    return ""


def cmd_fetch(args: argparse.Namespace) -> None:
    path = os.path.join(WORK, "Kioku-upstream.ipa")
    download_checked(load("upstream.json")["version"], path)
    output(python=_app_python(path) or "3.13", ipa=path)


def cmd_build(args: argparse.Namespace) -> None:
    ipa = args.ipa or os.path.join(WORK, "Kioku-upstream.ipa")
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, IPA_NAME)
    anki_build = _anki(load("upstream.json", {"version": {}}))
    report = patch_ipa.patch(ipa, out, seq=args.seq, here=ROOT, anki_build=anki_build)
    report["kit_fingerprint"] = kit_fingerprint()
    save("report.json", report)
    log(
        f"built {out}: Kioku {report['kioku']} ({report['bundle_version']}), Anki {report['anki']}, "
        f"kit {report['kit']}; {report['addon']}; {report['bytecode']}; {report['fastpb']}"
    )
    for line in report["moved"]:
        log(f"  moved: {line}")
    output(bundle_version=report["bundle_version"], moved=str(len(report["moved"])))


# --- the tests -------------------------------------------------------------------------------


class NoTestFolder(Exception):
    pass


def test_folder(ipa: str, where: str, build_from: str) -> tuple[dict, str]:
    """An IPA made ready for test/run.py, in where: its own anki and aqt with a stock Linux engine of the same Anki.
    Returns the variables that name it (test/paths.py), and which engine it is. build_from: the IPA that the tests of
    patch_ipa.py start from."""
    app_root, real = os.path.join(where, "app"), os.path.join(where, "real")
    shutil.rmtree(app_root, ignore_errors=True)
    with zipfile.ZipFile(ipa) as z:
        z.extractall(app_root)
    app = ipa_archive.app_dir(app_root)
    stock = patch_ipa.anki_version(app)["anki"].split("+")[0]
    # nothing of this run on GitHub: some tests try the steps of this tool themselves
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "GH_", "ACTIONS_", "RUNNER_", *ASKED))}
    env.update(KIOKU_APP=app, KIOKU_REAL=real, KIOKU_IPA=build_from, QT_QPA_PLATFORM="offscreen")
    said = ""
    for version in ([stock] if stock else []) + [""]:
        made = subprocess.run(
            ["sh", os.path.join(ROOT, "test", "make_real.sh"), app, real],
            env=dict(env, ANKI_STOCK=version),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        if made.returncode == 0:
            return env, f"stock Anki {version or 'latest'} engine"
        said = made.stdout[-800:]
    raise NoTestFolder(f"make_real.sh: {said}")


def run_tests(env: dict, out: str, total: int, names: list[str] | None = None) -> dict:
    """test/run.py on all tests or these: their names in passed, alone, failed and unfinished. Its logs go into out."""
    shutil.rmtree(out, ignore_errors=True)
    limits = ["--limit", str(TEST_LIMIT), "--total", str(total)]
    run = [sys.executable, os.path.join(ROOT, "test", "run.py"), "--out", out, *limits, *(names or [])]
    subprocess.run(run, env=env)
    with open(os.path.join(out, "results.json"), encoding="utf-8") as f:
        return json.load(f)


def older_folder() -> tuple[dict, str]:
    """The build that the stores offer now, made ready like the new one: its variables and its number."""
    source = fetch_json(f"https://github.com/{repo()}/releases/download/{SOURCE_TAG}/apps.json")
    offers = source["apps"][0]["versions"][0]
    where = os.path.join(WORK, "older")
    ipa = os.path.join(where, IPA_NAME)
    download_checked(offers, ipa)
    env, _engine = test_folder(ipa, where, ipa)
    return env, offers["buildVersion"]


def offered(state: dict) -> dict:
    """What the build that the source offers was made from, and which tests failed with it. (A state.json from before
    -135 knows only the last build, whether it was offered or held back.)"""
    return state.get("offered") or (state if state.get("published") else {})


def judge(failed: list[str], before: dict, kit: str, same_kioku: bool, older: dict | None) -> dict[str, dict]:
    """Which of the tests that failed hold a new build back: {name: {"holds": yes or no, "why": …}}.

    - The ESSENTIAL ones have to pass.
    - One that passes with the build the stores offer now (before) holds the new one back, whatever changed.
    - One that fails there too is GitHub's machine or an old fault, if only Kioku changed: it doesn't. If the kit
      changed, that may be why, and both builds would show it. So it holds the build back, unless it had failed when
      the build before was published (state.json keeps the names). A new name stops a build once; "Publish even if…"
      makes it a known one.
    - If the build before can't be tried, every failure counts.

    older: what run_tests said of the build before, None if it couldn't be tried. Not asked for if both are made from
    the same Kioku (same_kioku), whose Anki code would do the same again."""
    said = {}
    for name in failed:
        holds, why = True, "new since the build before"
        if name in ESSENTIAL:
            why = "has to pass"
        elif not same_kioku and older is None:
            why = "the build before couldn't be tried"
        elif not same_kioku and name in older["unfinished"]:
            why = "no time was left to try the build before"
        elif not same_kioku and name not in older["failed"]:
            why = "passes with the build before"
        elif before.get("kit") == kit:
            holds, why = False, "the same app as before" if same_kioku else "fails with the build before too"
        elif name in before.get("failed", ()):
            holds, why = False, "failed when the build before was published too"
        said[name] = {"holds": holds, "why": why}
    return said


def try_all(env: dict, report: dict, logs: str) -> dict:
    """All tests on the new build, and those that fail on the build before."""
    new = run_tests(env, os.path.join(logs, "new"), TEST_TOTAL)
    before = offered(load("state.json", {}))
    same_kioku = _same_upstream(before, load("upstream.json")["version"])
    older, number, note = None, before.get("built", ""), ""
    if not same_kioku and set(new["failed"]) - set(ESSENTIAL):
        log("\nThe tests that failed, with the build that the stores offer now:")
        try:
            older_env, number = older_folder()
            older = run_tests(older_env, os.path.join(logs, "older"), OLDER_TOTAL, new["failed"])
        except (NoTestFolder, SystemExit, OSError, ValueError, LookupError) as e:
            note = f"The build before couldn't be tried, so every failure counts ({str(e) or type(e).__name__})."
            log(note)
    failed = judge(new["failed"], before, report.get("kit_fingerprint", ""), same_kioku, older)
    failed.update({n: {"holds": True, "why": "didn't end in time"} for n in new["unfinished"]})
    ran = {*new["passed"], *failed}
    failed.update({n: {"holds": True, "why": "has to pass, but wasn't run"} for n in ESSENTIAL if n not in ran})
    for name in failed:
        failed[name]["tail"] = _tail(os.path.join(logs, "new"), name)
    return {"passed": new["passed"], "alone": new["alone"], "failed": failed, "before": number, "note": note}


def _tail(out: str, name: str) -> str:
    """What a test said went wrong and its last lines, each cut to a length that a page can show."""
    for file in (f"{name}.log", f"{name}.first.log"):
        try:
            with open(os.path.join(out, file), encoding="utf-8", errors="replace") as f:
                said = f.read().strip().splitlines()
            # (what Qt says of every window, without a screen)
            lines = [line[:200] for line in said if not line.startswith("This plugin does not support")]
            return "\n".join([line for line in lines[:-10] if line.startswith("FAIL")][:8] + lines[-10:])
        except OSError:
            continue
    return ""


def cmd_test(args: argparse.Namespace) -> None:
    """All of the kit's tests with the new build's own anki and aqt. Results in work/tests.json, logs in out/tests."""
    report = load("report.json")
    tests: dict = {"passed": [], "failed": {}, "env": ""}
    try:
        env, engine = test_folder(os.path.join(OUT, IPA_NAME), WORK, os.path.join(WORK, "Kioku-upstream.ipa"))
        tests = {**try_all(env, report, os.path.join(OUT, "tests")), "env": engine}
    except (NoTestFolder, OSError, ValueError) as e:  # (the last two: run.py left no results)
        tests["failed"]["setup"] = {"holds": True, "why": "the tests couldn't be run", "tail": str(e)}
    save("tests.json", tests)
    held = holding(report, tests)
    for name, f in tests["failed"].items():
        log(f"\n::{'error' if f['holds'] else 'notice'}::{name}: {f['why']}\n{f['tail']}")
    log("\n" + (f"held back by {', '.join(held)}" if held else "nothing holds it back"))
    lines = [f"## Kioku {report['kioku']} build {report['kioku_build']} with {report['kit']}", *moved_lines(report)]
    lines += test_lines(tests)
    if asked("ONLY_TEST"):
        lines += ["", f"**Nothing was published.** This build would be {'held back' if held else 'offered'}."]
    summary("\n".join(lines))
    output(held="yes" if held else "no")


def holding(report: dict, tests: dict) -> list[str]:
    """What keeps a build from being offered. Nothing, if all is well."""
    if not tests.get("passed") and not tests.get("failed"):
        return ["no test ran"]
    return [*report["moved"], *(name for name, f in (tests.get("failed") or {}).items() if f["holds"])]


def moved_lines(report: dict) -> list[str]:
    if not report["moved"]:
        return ["Every patch point found."]
    return ["Patch points that moved (those features switch themselves off):", *(f"- {m}" for m in report["moved"])]


def test_lines(tests: dict) -> list[str]:
    """How the tests went, for the release's notes, the issue and the run's page on GitHub."""
    passed, failed = tests.get("passed") or [], tests.get("failed") or {}
    if not passed and not failed:
        return ["The tests didn't run."]
    engine = f" ({tests['env']})" if tests.get("env") else ""
    lines = [f"Tests: {len(passed)} of {len(passed) + len(failed)} passed{engine}."]
    count = {name: f for name, f in sorted(failed.items()) if f["holds"]}
    if count:
        lines += ["", "Failed:", *(f"- {name} ({f['why']})" for name, f in count.items())]
        for name, f in list(count.items())[:8]:  # (a page holds only so much)
            lines += ["", f"{name}:", "```", *f["tail"].replace("```", "").splitlines(), "```"]
    others = {name: f for name, f in sorted(failed.items()) if not f["holds"]}
    if others:
        lines += ["", "Failed, but not because of this build:"]
        lines += [f"- {name} ({f['why']})" for name, f in others.items()]
    if failed and tests.get("before"):
        lines += ["", f"The build before is {tests['before']}."]
    if tests.get("note"):
        lines += ["", tests["note"]]
    if tests.get("alone"):
        lines += ["", f"Passed only at the second try: {', '.join(tests['alone'])}."]
    return lines


def _ipa_info(ipa: str) -> dict:
    with zipfile.ZipFile(ipa) as z:
        name = next(n for n in z.namelist() if n.count("/") == 2 and n.endswith(".app/Info.plist"))
        return plistlib.loads(z.read(name))


def whats_new(root: str = ROOT) -> str:
    """The newest entry of CHANGELOG.md as plain text, which is what the stores show."""
    try:
        with open(os.path.join(root, "CHANGELOG.md"), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return ""
    entry = re.search(r"^## .*?$(.*?)(?=^## |\Z)", text, re.M | re.S)
    lines: list[str] = []
    for line in (entry[1] if entry else "").strip().splitlines():
        if line and not re.match(r"#|- |\||```|\d+\. ", line) and lines and lines[-1]:  # (a line that runs on)
            lines[-1] += " " + line.strip()
        else:
            lines.append(re.sub(r"^#+ ", "", line))
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", "\n".join(lines))  # (a link's own words)
    return re.sub(r"\*\*|`", "", text).strip()


def source_json(up: dict, report: dict, info: dict, url: str, owner: str) -> dict:
    """The source the stores read: one app, its newest version. version and buildVersion are the IPA's own (SideStore
    checks them), privacy is the IPA's usage descriptions (it checks those too)."""
    app = up["app"]
    src = up["source"]
    privacy = {k: v for k, v in info.items() if k.startswith("NS") and k.endswith("UsageDescription")}
    entitlements = (app.get("appPermissions") or {}).get("entitlements", [])
    notes = "\n\n".join(filter(None, (whats_new(), release_notes(up, report, None, short=True))))
    me = repo()
    tint = app.get("tintColor") or src.get("tintColor") or "#2557D6"
    pictures = f"https://raw.githubusercontent.com/{me}/main/docs/images/"
    icon = pictures + "icon.png" if me else app.get("iconURL") or src.get("iconURL", "")
    about = {
        "name": NAME,
        "subtitle": "Anki desktop as an iPhone app, with RWKV and FSRS-7",
        "tintColor": tint,
        "iconURL": icon,
    }
    text = (
        "Kioku RWKV with an iPhone's look and feel: the deck list, Settings, menus and answer bar, gestures and game "
        "controllers, and a dashboard for the time that is left. Anki's desktop app underneath, add-ons included."
    )
    return {
        **about,
        "identifier": f"io.ankidesk.kioku.phonelayout.{(owner or 'local').lower()}",
        "description": f"{text} Use this source or mcgrizzz's, not both: they offer the same app.",
        "website": f"https://{owner.lower()}.github.io/{me.partition('/')[2]}/" if me else src.get("website", ""),
        "sourceURL": f"https://github.com/{me}/releases/download/{SOURCE_TAG}/apps.json" if me else "",
        "news": [],
        "apps": [
            {
                **about,
                "bundleIdentifier": report["bundle_id"],
                "developerName": app.get("developerName", "Kioku contributors"),
                "localizedDescription": text,
                "category": app.get("category", "utilities"),
                "screenshots": [f"{pictures}{name}.jpg" for name in SCREENSHOTS] if me else [],
                "appPermissions": {"entitlements": entitlements, "privacy": privacy},
                "versions": [
                    {
                        "version": str(info.get("CFBundleShortVersionString", report["kioku"])),
                        "buildVersion": str(info.get("CFBundleVersion", report["bundle_version"])),
                        "date": report["built"],
                        "localizedDescription": notes,
                        "downloadURL": url,
                        "size": report["size"],
                        "sha256": report["sha256"],
                        "minOSVersion": str(info.get("MinimumOSVersion", up["version"].get("minOSVersion", "17.0"))),
                    }
                ],
            }
        ],
    }


def named(report: dict) -> str:
    """A build's name, Kioku 26.11 (24.145.J128): Kioku RWKV's build, the kit's number and JSchoreels/anki's build.

    "" if the last isn't known. The install page shows it, and cuts the release's notes at the line that starts with it.
    """
    if not report.get("anki_build"):
        return ""
    kit = report["kit"].rpartition("-")[2]
    return f"Kioku {report['kioku']} ({report['kioku_build']}.{kit}.J{report['anki_build']})"


def release_notes(up: dict, report: dict, tests: dict | None, short: bool = False) -> str:
    v = up["version"]
    about = (
        f"Kioku {report['kioku']} build {report['kioku_build']} with the phone layout {report['kit']} "
        f"(build number {report['bundle_version']}). Anki {report['anki']} ({report['anki_hash']})."
    )
    if named(report):
        about = (
            f"{named(report)}: JSchoreels's Anki build {report['anki_build']} with version "
            f"{report['kit'].rpartition('-')[2]} of the changes here. Anki {report['anki']} ({report['anki_hash']}), "
            f"mcgrizzz's Kioku {report['kioku']} build {report['kioku_build']}."
        )
    lines = [about, ""]
    lines += moved_lines(report)
    if tests is not None:
        lines += [*test_lines(tests), ""]
    lines.append(f"{report['fastpb']}; {report['bytecode']}.")
    # (without the @ of its thanks: GitHub would call those people here)
    upstream_notes = re.sub(r"(?<![\w/])@(?=\w)", "", v.get("localizedDescription") or "").strip()
    if upstream_notes:
        theirs = upstream_notes.split("\n\n")[0] if short else upstream_notes
        lines += ["", "From mcgrizzz's Kioku RWKV:", "", theirs]
    return "\n".join(lines)


def cmd_publish(args: argparse.Namespace) -> None:
    up = load("upstream.json")
    report = load("report.json")
    tests = load("tests.json", {})  # (nothing there, as the test step didn't run, holds a build back too)
    held = holding(report, tests)
    ok = not held or asked("PUBLISH_ANYWAY")
    before = offered(load("state.json", {}))
    ipa = os.path.join(OUT, IPA_NAME)
    info = _ipa_info(ipa)
    tag = RELEASE_PREFIX + report["bundle_version"]
    me = repo()
    owner = me.split("/")[0] if me else ""
    url = f"https://github.com/{me}/releases/download/{tag}/{IPA_NAME}" if me else IPA_NAME
    notes = "\n\n".join(filter(None, (whats_new(), release_notes(up, report, tests))))
    source = source_json(up, report, info, url, owner)
    made_from = {
        "upstream_url": up["version"].get("downloadURL"),
        "upstream_sha256": up["version"].get("sha256"),
        "upstream_build": up["version"].get("buildVersion"),
        "upstream_date": up["version"].get("date"),
        "anki_build": report.get("anki_build"),
        "kit": report.get("kit_fingerprint", kit_fingerprint()),
        "built": report["bundle_version"],
        "date": report["built"],
        "failed": sorted(tests.get("failed") or []),  # (judge() asks for them when the next build is tested)
    }
    state = {**made_from, "published": ok, "offered": made_from if ok else before}
    files = {**({"apps.json": source} if ok else {}), "state.json": state}
    if args.dry_run:
        for name, data in files.items():
            write_json(os.path.join(args.dry_run, name), data)
        with open(os.path.join(args.dry_run, "notes.md"), "w", encoding="utf-8") as f:
            f.write(notes)
        log(f"dry run: {'published' if ok else 'held back'}; files in {args.dry_run}")
        return
    if asked("ONLY_TEST"):
        log("only a test: nothing is published")
        return
    if not me:
        raise SystemExit("publish needs GITHUB_REPOSITORY (it runs on GitHub)")
    if not ok and before.get("built") == report["bundle_version"]:  # (the run that published it, started again)
        raise SystemExit(f"held back ({'; '.join(held)}), and {tag} is what the stores offer already: left as it is")
    with tempfile.TemporaryDirectory() as tmp:
        notes_file = os.path.join(tmp, "notes.md")
        with open(notes_file, "w", encoding="utf-8") as f:
            f.write(notes)
        title = named(report) or f"Kioku {report['kioku']} ({report['bundle_version']})"
        title += "" if ok else " — held back"
        gh("release", "delete", tag, "--repo", me, "--yes", "--cleanup-tag", check=False)
        about = ["--title", title, "--notes-file", notes_file]
        gh("release", "create", tag, ipa, "--repo", me, *about, *(["--latest"] if ok else ["--prerelease"]))
        if not gh("release", "view", SOURCE_TAG, "--repo", me, "--json", "tagName", check=False):
            where = f"https://github.com/{me}/releases/download/{SOURCE_TAG}/apps.json"
            about = [
                "--title",
                "Source for the stores",
                "--notes",
                f"BariStore, SideStore, AltStore and LiveContainer read this: {where}",
            ]
            gh("release", "create", SOURCE_TAG, "--repo", me, *about, "--latest=false")
        # state.json goes first and comes last: if anything between fails, the next run does all of this again
        if ok:
            gh("release", "delete-asset", SOURCE_TAG, "state.json", "--repo", me, "--yes", check=False)
        for name, data in files.items():
            gh("release", "upload", SOURCE_TAG, write_json(os.path.join(tmp, name), data), "--repo", me, "--clobber")
    if ok:
        log(f"published {tag}; the source offers it")
        summary(f"**Offered to the stores** as build {report['bundle_version']}." + (" Asked for." if held else ""))
        _prune(me, keep=tag)
    else:
        log(f"::warning::held back {tag} (a pre-release, its notes say why); the source still offers the build before")
        summary(f"**Held back.** {tag} is a pre-release, and the stores still offer the build before.")
        _issue(me, report, tests, tag, notes)


def _prune(me: str, keep: str) -> None:
    """Once a new build (keep) is offered: the older ones go, but for the last KEEP_RELEASES that were offered, and
    those that were held back before it too."""
    fields = "tagName,createdAt,publishedAt,isPrerelease"
    listed = gh("release", "list", "--repo", me, "--limit", "100", "--json", fields, check=False)
    try:
        releases = json.loads(listed or "[]")
    except ValueError:
        return
    # (createdAt is the date of the commit, which several builds of one kit share)
    releases.sort(key=lambda r: r.get("publishedAt") or r["createdAt"], reverse=True)
    ours = [r for r in releases if r["tagName"].startswith(RELEASE_PREFIX)]
    stay = {keep, *[r["tagName"] for r in ours if not r.get("isPrerelease")][:KEEP_RELEASES]}
    for r in ours:
        if r["tagName"] not in stay:
            gh("release", "delete", r["tagName"], "--repo", me, "--yes", "--cleanup-tag", check=False)


def _issue(me: str, report: dict, tests: dict, tag: str, notes: str) -> None:
    title = named(report) or f"Kioku {report['kioku']} build {report['kioku_build']}"
    title += " needs a look before it is offered"
    found = gh(
        "issue",
        "list",
        "--repo",
        me,
        "--state",
        "open",
        "--search",
        f'in:title "{title}"',
        "--json",
        "title",
        check=False,
    )
    if title in (found or ""):
        return
    body = (
        f"The build is the pre-release {tag}. The source still offers the one before.\n\n{notes}\n\n"
        'To publish it anyway: Actions › Build Kioku › Run workflow, with "Publish even if…" ticked.'
    )
    gh("issue", "create", "--repo", me, "--title", title, "--body", body, check=False)


def cmd_local(args: argparse.Namespace) -> None:
    """On a computer: the newest Kioku RWKV (or --ipa) with this kit."""
    if args.ipa:
        ipa = args.ipa
        up = {"source": {}, "app": {}, "version": {"downloadURL": "", "localizedDescription": ""}}
    else:
        up = upstream_latest(config())
        v = up["version"]
        log(f"Kioku RWKV {v.get('version')} build {v.get('buildVersion', '?')} ({v.get('date', '')})")
        ipa = os.path.join(WORK, f"Kioku-upstream-{v.get('buildVersion', 'latest')}.ipa")
        if os.path.exists(ipa) and v.get("sha256") and ipa_kit.sha256(ipa) == v["sha256"]:
            log(f"already downloaded: {ipa}")
        else:
            download_checked(v, ipa)
    os.makedirs(OUT, exist_ok=True)
    tmp_out = os.path.join(OUT, IPA_NAME)
    report = patch_ipa.patch(ipa, tmp_out, seq=args.seq, here=ROOT)
    final = os.path.join(OUT, f"Kioku-RWKV-custom-{report['bundle_version']}.ipa")
    os.replace(tmp_out, final)
    log(release_notes(up, report, None, short=True))
    if not report["bytecode"].startswith("bytecode for"):
        log(f"note: {report['bytecode']} (install Python {report['python']} for faster first starts)")
    log(
        f"\nWrote {final}\nOpen it in BariStore, SideStore or AltStore: it installs over Kioku, whose collection stays."
    )


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="anything new? (GitHub)")
    c.add_argument("--force", action="store_true")
    sub.add_parser("fetch", help="download the newest Kioku RWKV IPA (GitHub)")
    b = sub.add_parser("build", help="patch it (GitHub)")
    b.add_argument("--seq", type=int, default=0)
    b.add_argument("--ipa", help="this IPA instead of the downloaded one")
    sub.add_parser("test", help="the kit's tests against it (GitHub)")
    pub = sub.add_parser("publish", help="release + the source for the stores (GitHub)")
    pub.add_argument("--dry-run", metavar="DIR", help="write apps.json, state.json, notes.md here instead")
    loc = sub.add_parser("local", help="on a computer: newest Kioku RWKV + this kit → out/")
    loc.add_argument("--ipa", help="use this Kioku IPA instead of downloading")
    loc.add_argument("--seq", type=int, default=0)
    args = p.parse_args()
    {
        "check": cmd_check,
        "fetch": cmd_fetch,
        "build": cmd_build,
        "test": cmd_test,
        "publish": cmd_publish,
        "local": cmd_local,
    }[args.cmd](args)


if __name__ == "__main__":
    main()
