"""-145: a Kioku RWKV built in this repository (.github/workflows/base.yml), for when Kioku RWKV's own source is behind
JSchoreels/anki. tools/kioku_update.py takes the newer of the two, and Kioku RWKV's again once that has caught up.

    python3 t145_builthere.py
"""
from __future__ import annotations

import argparse
import http.server
import json
import os
import plistlib
import re
import subprocess
import sys
import tempfile
import textwrap
import threading
import urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
sys.path[:0] = [HERE, KIT, os.path.join(KIT, "tools")]
for name in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
    os.environ.pop(name, None)
import kioku_update as tool  # noqa: E402
from tools.ipa import infoplist  # noqa: E402
from tools.ipa import kit as ipa_kit  # noqa: E402

FAILS, N = [], [0]


def check(what, ok, got=None):  # noqa: ANN001
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + what + ("" if ok or got is None else f"  {got!r}"[:600]), flush=True)
    if not ok:
        FAILS.append(what)


def read(*name: str) -> str:
    with open(os.path.join(KIT, *name), encoding="utf-8") as f:
        return f.read()


# --- two sources on this computer ----------------------------------------------------------------------
PAGES: dict = {}  # path: a source, or the HTTP status to answer with


class Sources(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        page = PAGES.get(self.path, 404)
        self.send_response(page if isinstance(page, int) else 200)
        self.end_headers()
        if not isinstance(page, int):
            self.wfile.write(json.dumps(page).encode())

    def log_message(self, *args) -> None:  # noqa: ANN002
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Sources)
threading.Thread(target=server.serve_forever, daemon=True).start()
at = f"http://127.0.0.1:{server.server_port}"
CFG = {"source": f"{at}/theirs", "built_here": f"{at}/ours", "bundle_id": "io.ankidesk.kioku"}


def source(name: str, build: str, anki: str = "") -> dict:
    version = {"version": "26.11", "buildVersion": build, "downloadURL": f"https://x/{name}.ipa", "sha256": name,
               "localizedDescription": anki and f"Anki {anki} from https://github.com/JSchoreels/anki, Kioku 4c208c9."}
    return {"name": name, "apps": [{"bundleIdentifier": "io.ankidesk.kioku", "name": name, "versions": [version]}]}


def latest(theirs, ours, cfg=CFG):  # noqa: ANN001
    PAGES.update({"/theirs": theirs, "/ours": ours})
    return tool.upstream_latest(cfg)


check("nothing built here (no such release): Kioku RWKV's", latest(source("theirs", "19"), 404)["version"]["sha256"] == "theirs")
up = latest(source("theirs", "19"), source("ours", "24"))
check("built here and newer: that one, with its own app and source beside it",
      (up["version"]["sha256"], up["app"]["name"], up["source"]["name"]) == ("ours", "ours", "ours"), up)
check("Kioku RWKV has caught up: its build again", latest(source("theirs", "25"), source("ours", "24"))["version"]["sha256"] == "theirs")
check("build 9 is older than build 24 (numbers, not texts)", latest(source("theirs", "9"), source("ours", "24"))["version"]["sha256"] == "ours")
check("the same build in both: the one built here stays, so that it isn't offered twice",
      latest(source("theirs", "24"), source("ours", "24"))["version"]["sha256"] == "ours")
check("a config without built_here: Kioku RWKV's alone",
      latest(source("theirs", "19"), source("ours", "24"), {k: v for k, v in CFG.items() if k != "built_here"})["version"]["sha256"] == "theirs")
A128, A129, NEXT = "26.11b1+fsrs7.build.128", "26.11b1+fsrs7.build.129", "26.12+fsrs7.build.130"
for what, theirs, ours, want in (
    ("theirs counts higher with an older Anki: the newer Anki stays", ("25", A128), ("24", A129), "ours"),
    ("they have the newer Anki: theirs, whatever the numbers", ("24", NEXT), ("25", A129), "theirs"),
    ("the same Anki: the higher number", ("25", A129), ("24", A129), "theirs"),
    ("one doesn't say which Anki: the numbers alone", ("25", ""), ("24", A129), "theirs"),
):
    got = latest(source("theirs", *theirs), source("ours", *ours))["version"]["sha256"]
    check(what, got == want, got)
try:
    latest(source("theirs", "19"), 503)
    stopped = False
except urllib.error.HTTPError:
    stopped = True
check("GitHub doesn't say what was built here: the run ends, instead of going back to the older one", stopped)

# --- base has lost its file (GitHub takes the old one away before it puts the new one there) ------------------------------
offers = {"upstream_build": "24", "upstream_url": "https://x/ours.ipa", "upstream_sha256": "ours", "kit": "kit"}
said: dict = {}
tool.output, tool.summary, tool.save = lambda **k: said.update(k), lambda _text: None, lambda *_a: ""
tool.kit_fingerprint, tool.config = lambda: "kit", lambda: CFG


def checked(theirs, ours, state=None, **env):  # noqa: ANN001
    """build=yes or no, or what stopped the run."""
    PAGES.update({"/theirs": theirs, "/ours": ours})
    tool.state_published = lambda: {**offers, "published": True} if state is None else state
    os.environ.update(env)
    try:
        tool.cmd_check(argparse.Namespace(force=False))
        return said["build"]
    except SystemExit as e:
        return str(e)
    finally:
        for name in env:
            del os.environ[name]


check("nothing new: no build", checked(source("theirs", "19"), source("ours", "24")) == "no", said)
got = checked(source("theirs", "19"), 404)
check("the stores offer 24 and only 19 is left: the run ends and says why", "older than build 24" in got, got)
check("... unless it is asked for", checked(source("theirs", "19"), 404, FORCE="true") == "yes", said)
check("... or only to test it", checked(source("theirs", "19"), 404, ONLY_TEST="true") == "yes", said)
check("... a newer one is built", checked(source("theirs", "25"), 404) == "yes", said)
held = {**offers, "published": False, "offered": {"upstream_build": "19", "kit": "old"}}
check("24 was held back, never offered: 19 is no step back", checked(source("theirs", "19"), 404, held) == "yes", said)

# --- the version that the stores go by: J128 with -145 ------------------------------------------------------------------
J128 = {**offers, "published": True, "anki_build": 128}
check("a newer Anki from the same Kioku: built", checked(source("theirs", "19"), source("next", "24", A129), J128) == "yes", said)
check("... from a Kioku with a lower number too", checked(source("theirs", "23", A129), 404, J128) == "yes", said)
got = checked(source("theirs", "25", A128.replace("128", "126")), 404, J128)
check("an older Anki under a higher number: the run ends and says why", "with J126 is older than build 24 with J128" in got, got)
got = checked(source("theirs", "25"), 404, J128)
check("a source that doesn't say which Anki: the run ends, and the stores are left alone", "doesn't say which build" in got, got)


def newer(a: str, b: str) -> bool:
    """BariStore's rule: the version's numbers alone."""
    return [int(n) for n in a.split(".")] > [int(n) for n in b.split(".")]


with tempfile.TemporaryDirectory() as tmp:
    def stamped(seq: int, anki_build: int) -> tuple:
        with open(os.path.join(tmp, "Info.plist"), "wb") as f:
            plistlib.dump({"CFBundleVersion": "24", "CFBundleShortVersionString": "26.11"}, f)
        infoplist.stamp_version(tmp, os.path.join(KIT, "custom"), seq, anki_build)
        with open(os.path.join(tmp, "Info.plist"), "rb") as f:
            info = plistlib.load(f)
        return info["CFBundleShortVersionString"], info["CFBundleVersion"]

    n = ipa_kit.number(os.path.join(KIT, "custom"))
    check("version and build: J128, the kit, the run", stamped(22, 128) == (f"128.{n}.22",) * 2, stamped(22, 128))
    check("... higher than what the stores had before", newer(stamped(22, 128)[0], "26.11.19145"))
    check("... and every next one is higher, with the same Anki and the same kit too",
          newer(stamped(23, 128)[0], stamped(22, 128)[0]) and newer(stamped(24, 129)[0], stamped(23, 128)[0]))
report = {"kioku": "26.11", "kioku_build": "24", "kit": "2027.01.01-145", "bundle_version": "128.145.22", "anki": "26.11b1+fsrs7",
          "anki_hash": "6b3c8cbb", "anki_build": 128, "moved": [], "fastpb": "p", "bytecode": "b"}
notes = tool.release_notes({"version": {}}, report, None)
NAME = "Kioku 26.11 (24.145.J128)"
check("its name in the release and its notes", tool.named(report) == NAME and notes.startswith(NAME + ": JSchoreels's Anki build 128 with version 145"), notes)
cut = re.search(r"\.split\(/(.+?)/m\)", read("docs", "index.html"))[1]  # (where the install page's What changed ends)
for what, line in (("this build's", notes), ("one patched by hand", tool.release_notes({"version": {}}, {**report, "anki_build": 0}, None)),
                   ("the first one with J128", "J128 · 145: JSchoreels's Anki build 128")):
    new = "Kioku RWKV (bsk) is new.\n\nAdded\n\n- One thing.\n\n"
    got = re.split(cut, new + line, flags=re.M)[0]
    check(f"the install page: What changed ends before the line about the build, {what}", got == new, got)
check("an IPA patched by hand has no J", tool.named({**report, "anki_build": 0}) == "")
check("a number of another kind stops nothing", checked(source("theirs", "214.1"), source("ours", "24")) == "yes", said)
server.shutdown()

# --- the workflow --------------------------------------------------------------------------------------
flow, cfg = read(".github", "workflows", "base.yml"), json.loads(read("tools", "upstream.json"))
check("upstream.json names the release that base.yml fills",
      "built_here" not in cfg or re.fullmatch(r"https://github\.com/[^/]+/[^/]+/releases/download/base/apps\.json", cfg["built_here"]), cfg)
check("base.yml: the same release", "TAG: base\n" in flow)
check("base.yml: only by hand", re.findall(r"^  (\w+):", flow.split("\non:\n")[1].split("\npermissions:")[0], re.M) == ["workflow_dispatch"])
check("base.yml: no Mac's time of a private repository", "if: github.event.repository.private != true" in flow)
jobs = dict(re.findall(r"^  (\w+):\n(.*?)(?=^  \w+:\n|\Z)", flow.split("\njobs:\n")[1], re.M | re.S))
check("base.yml: what runs Kioku RWKV's scripts can't write to this repository",
      "\n  contents: read\n" in flow and [n for n, text in jobs.items() if "contents: write" in text] == ["publish"]
      and "checkout" not in jobs["publish"], list(jobs))

# its step that moves Kioku RWKV to a release of JSchoreels/anki, run as it is on repositories on this computer
step = textwrap.dedent(re.search(r"- name: The Anki asked for\n.*?run: \|\n(.*?)\n\n", jobs["wheels"], re.S)[1])
with tempfile.TemporaryDirectory() as tmp:
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_COUNT": "3",
           "GIT_CONFIG_KEY_0": f"url.{tmp}/.insteadOf", "GIT_CONFIG_VALUE_0": "https://github.com/",
           "GIT_CONFIG_KEY_1": "user.name", "GIT_CONFIG_VALUE_1": "t", "GIT_CONFIG_KEY_2": "user.email", "GIT_CONFIG_VALUE_2": "t@t",
           "KIOKU": "mcgrizzz/kioku-rwkv", "PATH": tmp + os.pathsep + os.environ["PATH"]}

    def git(where: str, *args: str) -> str:
        return subprocess.run(["git", "-C", os.path.join(tmp, where), *args], env=env, check=True, capture_output=True, text=True).stdout.strip()

    def versions(base: str, release: str, commit: str) -> str:
        return f"ANKI_TAG={base}\nANKI_REPO=https://github.com/JSchoreels/anki\nANKI_REF={commit}\nANKI_RELEASE={release}\nQT_VERSION=6\n"

    def commit(where: str, text: str) -> str:
        os.makedirs(os.path.join(tmp, where, "shared"), exist_ok=True)
        with open(os.path.join(tmp, where, "shared", "versions.env"), "w", encoding="utf-8") as f:
            f.write(text)
        git(where, "add", "-A")
        git(where, "commit", "-qm", "x")
        return git(where, "rev-parse", "HEAD")

    for where in ("JSchoreels/anki", "mcgrizzz/kioku-rwkv"):
        os.makedirs(os.path.join(tmp, where))
        git(where, "init", "-qb", "main")
    at_tag = {}
    for tag in (A128, A129, NEXT, "26.13+fsrs7.build.131"):
        at_tag[tag] = commit("JSchoreels/anki", tag)
        git("JSchoreels/anki", "tag", *(["-am", "x"] if tag == A129 else []), tag)  # (with a message, a tag is an object of its own)
    was = versions("26.11b1", A128, at_tag[A128])
    main = commit("mcgrizzz/kioku-rwkv", was)
    git("mcgrizzz/kioku-rwkv", "checkout", "-qb", f"rwkv-watch/{NEXT}")
    moved = versions("26.12", NEXT, at_tag[NEXT]).replace("QT_VERSION=6", "QT_VERSION=7")
    branch = commit("mcgrizzz/kioku-rwkv", moved)
    git("mcgrizzz/kioku-rwkv", "checkout", "-q", "main")
    with open(os.path.join(tmp, "gh"), "w", encoding="utf-8") as f:
        f.write(f"#!/bin/sh\n[ \"$2\" = repos/JSchoreels/anki/releases/latest ] && echo '{A129}'\n")
    os.chmod(os.path.join(tmp, "gh"), 0o755)

    def asked_for(tag: str) -> tuple:
        """(exit code, what it said, shared/versions.env after it, the commit it is at)"""
        git("", "clone", "-q", "--depth", "1", f"file://{tmp}/mcgrizzz/kioku-rwkv", "work")
        work = os.path.join(tmp, "work")
        ran = subprocess.run(["bash", "-eo", "pipefail", "-c", step], cwd=work, env={**env, "TAG": tag}, capture_output=True, text=True)
        with open(os.path.join(work, "shared", "versions.env"), encoding="utf-8") as f:
            result = ran.returncode, ran.stdout + ran.stderr, f.read(), git("work", "rev-parse", "HEAD")
        subprocess.run(["rm", "-rf", work], check=True)
        return result

    newest = versions("26.11b1", A129, at_tag[A129])
    got = asked_for("latest")
    check("latest: its newest release, and nothing else changes", (got[0], got[2], got[3]) == (0, newest, main), got)
    check("a release by its name", asked_for(A129)[::2] == (0, newest), asked_for(A129))
    check("the one Kioku RWKV has already: the same again", asked_for(A128)[::2] == (0, was), asked_for(A128))
    got = asked_for(NEXT)
    check("a new version of Anki: Kioku RWKV's branch for it, with its own Qt", (got[0], got[2], got[3]) == (0, moved, branch), got)
    got = asked_for("26.13+fsrs7.build.131")
    check("... no branch yet: it stops and says so", got[0] == 1 and "no branch rwkv-watch/26.13+fsrs7.build.131" in got[1], got)
    got = asked_for("26.11b1+fsrs7.build.999")
    check("no such release: it stops and says so", got[0] == 1 and "has no release 26.11b1+fsrs7.build.999" in got[1], got)
check("base.yml: the Mac builds the same Anki as the wheels", 'shared/versions.env dist/' in jobs["wheels"] and "anki-wheels/versions.env\" ../shared/versions.env" in jobs["ios"])
check("a release named base is never cleared away as an old build", not "base".startswith(tool.RELEASE_PREFIX))

print(f"\n{N[0] - len(FAILS)} of {N[0]} passed" + (f"; FAILED: {FAILS}" if FAILS else ""))
sys.exit(1 if FAILS else 0)
