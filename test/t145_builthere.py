"""-145: a Kioku RWKV built in this repository (.github/workflows/base.yml), for when Kioku RWKV's own source is behind
JSchoreels/anki. tools/kioku_update.py takes the newer of the two, and Kioku RWKV's again once that has caught up.

    python3 t145_builthere.py
"""
from __future__ import annotations

import argparse
import http.server
import json
import os
import re
import sys
import threading
import urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
sys.path[:0] = [HERE, KIT, os.path.join(KIT, "tools")]
for name in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
    os.environ.pop(name, None)
import kioku_update as tool  # noqa: E402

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


def source(name: str, build: str) -> dict:
    version = {"version": "26.11", "buildVersion": build, "downloadURL": f"https://x/{name}.ipa", "sha256": name}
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
check("a release named base is never cleared away as an old build", not "base".startswith(tool.RELEASE_PREFIX))

print(f"\n{N[0] - len(FAILS)} of {N[0]} passed" + (f"; FAILED: {FAILS}" if FAILS else ""))
sys.exit(1 if FAILS else 0)
