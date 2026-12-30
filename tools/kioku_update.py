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
    test      the kit's tests against the new build's own Anki code
    publish   a release with the IPA; then, if every patch point was found
              and the tests passed, the source for BariStore, SideStore,
              AltStore and LiveContainer (releases/download/source/apps.json)
              offers it as an update.
              Otherwise the IPA is a pre-release and an issue says why; a run
              started by hand builds that combination again (and publishes
              it with "Publish even if…" ticked).

Upstream is the source Kioku RWKV publishes (tools/upstream.json). Nothing
here needs more than the Python standard library and, on GitHub, `gh`.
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
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import patch_ipa  # noqa: E402
from tools.ipa import kit as ipa_kit  # noqa: E402

WORK = os.path.join(ROOT, "work")
OUT = os.path.join(ROOT, "out")
UPSTREAM_CONFIG = os.path.join(HERE, "upstream.json")
SOURCE_TAG = "source"  # the release that holds apps.json and state.json
RELEASE_PREFIX = "kioku-"
KEEP_RELEASES = 3
IPA_NAME = "Kioku-RWKV-custom.ipa"
NAME = "Kioku Custom"
SCREENSHOTS = ("decks", "card", "settings", "session", "calibration", "decks-dark")  # of docs/images
# the kit's own files: a change to any of them is a new build
KIT_PATHS = ("custom", "addons", "native", "appicons", "patch_ipa.py", os.path.join("tools", "ipa"))
# run on GitHub against each new build (KIOKU_APP + KIOKU_REAL); see test/README.md
CI_TESTS = ("t127_core.py", "t32_real.py", "t32_apply.py", "t32_typed.py", "t40.py", "t41.py", "t42.py")


# --- small helpers ---------------------------------------------------------------------------


def log(text: str) -> None:
    print(text, flush=True)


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
    """The newest version of Kioku RWKV that its source offers, with the
    source's app fields (name, icon, permissions) beside it."""
    source = fetch_json(cfg["source"])
    apps = [a for a in source.get("apps", []) if a.get("bundleIdentifier") == cfg["bundle_id"]]
    if not apps:
        raise SystemExit(f"{cfg['source']}: no app {cfg['bundle_id']}")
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
    force = str(os.environ.get("FORCE", "")).lower() in ("1", "true", "yes") or args.force
    reasons = []
    if force:
        reasons.append("asked for")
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
    output(
        build="yes" if reasons else "no",
        reason="; ".join(reasons) or f"nothing new (Kioku build {v.get('buildVersion', '?')}, kit {kit})",
        kit=kit,
    )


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
    report = patch_ipa.patch(ipa, out, seq=args.seq, here=ROOT)
    report["kit_fingerprint"] = kit_fingerprint()
    save("report.json", report)
    log(
        f"built {out}: Kioku {report['kioku']} ({report['bundle_version']}), Anki {report['anki']}, "
        f"kit {report['kit']}; {report['addon']}; {report['bytecode']}; {report['fastpb']}"
    )
    for line in report["moved"]:
        log(f"  moved: {line}")
    output(bundle_version=report["bundle_version"], moved=str(len(report["moved"])))


def cmd_test(args: argparse.Namespace) -> None:
    """The kit's tests with the new build's own anki/aqt (and a stock Linux
    engine of the same Anki version). Results in work/tests.json."""
    report = load("report.json")
    app_root = os.path.join(WORK, "app")
    shutil.rmtree(app_root, ignore_errors=True)
    with zipfile.ZipFile(os.path.join(OUT, IPA_NAME)) as z:
        z.extractall(app_root)
    apps = [d for d in os.listdir(os.path.join(app_root, "Payload")) if d.endswith(".app")]
    app = os.path.join(app_root, "Payload", apps[0])
    real = os.path.join(WORK, "real")
    stock = (report.get("anki") or "").split("+")[0]
    env = dict(os.environ, KIOKU_APP=app, KIOKU_REAL=real, QT_QPA_PLATFORM="offscreen")
    results: dict = {"passed": [], "failed": [], "env": ""}
    made = None
    for version in ([stock] if stock else []) + [""]:
        made = subprocess.run(
            ["sh", os.path.join(ROOT, "test", "make_real.sh"), app, real],
            env=dict(env, ANKI_STOCK=version),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        if made.returncode == 0:
            results["env"] = f"stock Anki {version or 'latest'} engine"
            break
    if made is None or made.returncode != 0:
        results["failed"].append("test setup (make_real.sh): " + (made.stdout[-800:] if made else ""))
        save("tests.json", results)
        log(results["failed"][0])
        return
    for name in CI_TESTS:
        path = os.path.join(ROOT, "test", name)
        if not os.path.exists(path):
            log(f"{name}: not in the kit, skipped")
            continue
        try:
            run = subprocess.run(
                [sys.executable, path],
                cwd=os.path.join(ROOT, "test"),
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=900,
            )
            code, text = run.returncode, run.stdout
        except subprocess.TimeoutExpired as e:
            out = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
            code, text = -1, f"timed out after 900 s\n{out}"
        ok = _passed(code, str(text))
        tail = "\n".join(str(text).strip().splitlines()[-12:])
        (results["passed"] if ok else results["failed"]).append(name if ok else f"{name}:\n{tail}")
        after = f" (then exit code {code}, after its result)" if ok and code else ""
        log(f"{name}: {'ok' if ok else 'FAILED'}{after}")
        if not ok:
            log(tail)
    save("tests.json", results)


_RESULT = re.compile(r"(?:t\w+: )?(\d+)(?: of |/)(\d+)\b")


def _passed(code: int, text: str) -> bool:
    """Exit code 0; or the segmentation fault Qt's offscreen platform sometimes
    has at interpreter exit (the suite counts it as noise too), once the
    test printed its result ("OK", "t42: ok", "55 of 55 checks", "57/57") with
    no FAIL line."""
    if code == 0:
        return True
    if code not in (-11, 139):
        return False
    lines = [line.strip() for line in text.splitlines()]
    if any(line.startswith("FAIL") for line in lines):
        return False
    for line in lines:
        found = _RESULT.match(line)
        if line == "OK" or line.endswith(": ok") or (found and found.group(1) == found.group(2)):
            return True
    return False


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
        "description": f"{text} Use this source or Kioku RWKV's own, not both: they offer the same app.",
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


def release_notes(up: dict, report: dict, tests: dict | None, short: bool = False) -> str:
    v = up["version"]
    lines = [
        f"Kioku {report['kioku']} build {report['kioku_build']} with the phone layout {report['kit']} "
        f"(build number {report['bundle_version']}). Anki {report['anki']} ({report['anki_hash']}).",
        "",
    ]
    if report["moved"]:
        lines.append("Patch points that moved (those features switch themselves off):")
        lines += [f"- {m}" for m in report["moved"]]
    else:
        lines.append("Every patch point found.")
    if tests is not None:
        if tests.get("failed"):
            lines.append(f"Tests: {len(tests['failed'])} failed ({tests.get('env', '')}):")
            lines += ["```", *[t for f in tests["failed"] for t in f.splitlines()], "```"]
        else:
            lines.append(f"Tests: {len(tests.get('passed', []))} passed ({tests.get('env', '')}).")
    lines.append(f"{report['fastpb']}; {report['bytecode']}.")
    # (without the @ of its thanks: GitHub would call those people here)
    upstream_notes = re.sub(r"(?<![\w/])@(?=\w)", "", v.get("localizedDescription") or "").strip()
    if upstream_notes:
        lines += ["", "From Kioku RWKV:", "", upstream_notes if not short else upstream_notes.split("\n\n")[0]]
    return "\n".join(lines)


def cmd_publish(args: argparse.Namespace) -> None:
    up = load("upstream.json")
    report = load("report.json")
    # no results (the test step didn't run) or none passed holds a build back too
    tests = load(
        "tests.json", {"passed": [], "failed": ["the tests didn't run (no work/tests.json)"], "env": "not run"}
    )
    anyway = str(os.environ.get("PUBLISH_ANYWAY", "")).lower() in ("1", "true", "yes")
    if not tests.get("passed") and not tests.get("failed"):
        tests["failed"] = ["no test ran"]
    ok = (not report["moved"] and not tests.get("failed")) or anyway
    ipa = os.path.join(OUT, IPA_NAME)
    info = _ipa_info(ipa)
    tag = RELEASE_PREFIX + report["bundle_version"]
    me = repo()
    owner = me.split("/")[0] if me else ""
    url = f"https://github.com/{me}/releases/download/{tag}/{IPA_NAME}" if me else IPA_NAME
    notes = "\n\n".join(filter(None, (whats_new(), release_notes(up, report, tests))))
    source = source_json(up, report, info, url, owner)
    state = {
        "upstream_url": up["version"].get("downloadURL"),
        "upstream_sha256": up["version"].get("sha256"),
        "upstream_build": up["version"].get("buildVersion"),
        "upstream_date": up["version"].get("date"),
        "kit": report.get("kit_fingerprint", kit_fingerprint()),
        "built": report["bundle_version"],
        "published": ok,
        "date": report["built"],
    }
    files = {**({"apps.json": source} if ok else {}), "state.json": state}
    if args.dry_run:
        for name, data in files.items():
            write_json(os.path.join(args.dry_run, name), data)
        with open(os.path.join(args.dry_run, "notes.md"), "w", encoding="utf-8") as f:
            f.write(notes)
        log(f"dry run: {'published' if ok else 'held back'}; files in {args.dry_run}")
        return
    if not me:
        raise SystemExit("publish needs GITHUB_REPOSITORY (it runs on GitHub)")
    with tempfile.TemporaryDirectory() as tmp:
        notes_file = os.path.join(tmp, "notes.md")
        with open(notes_file, "w", encoding="utf-8") as f:
            f.write(notes)
        title = f"Kioku {report['kioku']} ({report['bundle_version']})" + ("" if ok else " — held back")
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
        _prune(me, keep=tag)
    else:
        log(f"::warning::held back {tag} (a pre-release, its notes say why); the source still offers the build before")
        _issue(me, report, tests, tag, notes)


def _prune(me: str, keep: str) -> None:
    listed = gh("release", "list", "--repo", me, "--limit", "100", "--json", "tagName,createdAt", check=False)
    try:
        releases = json.loads(listed or "[]")
    except ValueError:
        return
    ours = sorted(
        (r for r in releases if r["tagName"].startswith(RELEASE_PREFIX)), key=lambda r: r["createdAt"], reverse=True
    )
    for r in ours[KEEP_RELEASES:]:
        if r["tagName"] != keep:
            gh("release", "delete", r["tagName"], "--repo", me, "--yes", "--cleanup-tag", check=False)


def _issue(me: str, report: dict, tests: dict, tag: str, notes: str) -> None:
    title = f"Kioku {report['kioku']} build {report['kioku_build']} needs a look before it is offered"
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
