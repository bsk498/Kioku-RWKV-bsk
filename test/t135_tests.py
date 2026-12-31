"""-135: all of the kit's tests before an update is offered, not seven of them. Which failure holds a build back
(tools/kioku_update.py), what the build that is offered leaves behind for that, "Only build and test", which old builds go,
and test/run.py stopping a test that hangs. GitHub, the older build and the tests themselves are stand-ins here.

    python3 t135_tests.py
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types
import urllib.error
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
sys.path[:0] = [HERE, KIT, os.path.join(KIT, "tools")]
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


for name in ("GITHUB_REPOSITORY", "GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY", "GITHUB_EVENT_NAME", *tool.ASKED):
    os.environ.pop(name, None)

# --- a run on GitHub, with stand-ins -------------------------------------------------------------------
OLD, NEW = {"downloadURL": "u", "sha256": "a", "buildVersion": "19"}, {"downloadURL": "u", "sha256": "b", "buildVersion": "20"}
OFFERED = {"upstream_url": "u", "upstream_sha256": "a", "upstream_build": "19", "kit": "kit1", "built": "19.134.3", "failed": ["t50"]}
ALL = [*tool.ESSENTIAL, "t50", "t94", "t97"]


class Run:
    """One run of the workflow: which Kioku, which kit, the state.json before it, what fails on the new build and (older)
    on the one before. What came of it is in tests, state, calls (gh), summary, out."""

    def __init__(self, state, kioku=NEW, kit="kit1", fails=(), older=(), moved=(), unfinished=(), older_unfinished=(), steps="test publish",
                 seq=9, releases=(), **ticked) -> None:  # noqa: ANN001, ANN003
        self.calls, self.older_tried = [], None
        self.tests, self.state, self.stopped, self.notes = {}, None, "", ""
        number = f"{kioku['buildVersion']}.134.{seq}"
        report = {"kioku": "26.11", "kioku_build": kioku["buildVersion"], "kit": "2026.12.31-134", "bundle_version": number, "moved": list(moved),
                  "bundle_id": "io.ankidesk.kioku", "anki": "26.11", "anki_hash": "ab", "fastpb": "p", "bytecode": "b", "size": 5,
                  "built": "2026-12-31T10:00:00Z", "sha256": "ff", "kit_fingerprint": kit}

        def results(env, out, total, names=None):  # noqa: ANN001, ANN202
            bad, late = (older, older_unfinished) if env == "older" else (fails, unfinished)
            if env == "older":
                self.older_tried = names
            names = names or ALL
            os.makedirs(out)
            for n in bad:
                with open(os.path.join(out, f"{n}.log"), "w", encoding="utf-8") as f:
                    f.write(f"ok   one\nFAIL {n} is off\n" + "ok   more\n" * 30 + "31 of 32 passed\n" + "This plugin does not support raise()\n" * 12)
            return {"passed": [n for n in names if n not in bad and n not in late], "alone": [], "failed": [n for n in names if n in bad],
                    "unfinished": [n for n in names if n in late]}

        def older_folder():  # noqa: ANN202
            self.older_tried = []
            if older is None:
                raise urllib.error.URLError("no such file")
            return "older", "19.134.3"

        def gh(*args, check=True, capture=True):  # noqa: ANN001, ANN002, ANN202
            self.calls.append(args)
            if args[:2] == ("release", "list"):
                return json.dumps(list(releases))
            if args[:2] == ("release", "create") and "--notes-file" in args:
                with open(args[args.index("--notes-file") + 1], encoding="utf-8") as f:
                    self.notes = f.read()
            if args[:2] == ("release", "upload") and args[3].endswith("state.json"):
                with open(args[3], encoding="utf-8") as f:
                    self.state = json.load(f)
            return ""

        with tempfile.TemporaryDirectory() as tmp:
            tool.WORK = tool.OUT = tmp
            tool.test_folder, tool.run_tests, tool.older_folder, tool.gh = lambda *a: ("new", "an engine"), results, older_folder, gh
            tool._ipa_info = lambda ipa: {"CFBundleVersion": number}
            tool.upstream_latest = lambda cfg: {"source": {}, "app": {}, "version": kioku}
            tool.kit_fingerprint, tool.state_published = (lambda root="": kit), (lambda: state)
            os.environ.update(GITHUB_REPOSITORY="someone/kit", GITHUB_OUTPUT=f"{tmp}/out", GITHUB_STEP_SUMMARY=f"{tmp}/summary",
                              **{k: "true" for k in ticked})
            for name in ("out", "summary"):
                open(os.path.join(tmp, name), "w").close()
            try:
                with contextlib.redirect_stdout(io.StringIO()) as said:
                    tool.cmd_check(types.SimpleNamespace(force=False))
                    tool.save("report.json", report)
                    for step in steps.split():
                        {"test": tool.cmd_test, "publish": tool.cmd_publish}[step](types.SimpleNamespace(dry_run=None))
            except SystemExit as e:
                self.stopped = str(e)
            finally:
                for name in ("GITHUB_REPOSITORY", "GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY", *ticked):
                    os.environ.pop(name)
            self.log = said.getvalue()
            self.tests = tool.load("tests.json", {})
            with open(os.path.join(tmp, "summary"), encoding="utf-8") as f:
                self.summary = f.read()
            with open(os.path.join(tmp, "out"), encoding="utf-8") as f:
                self.out = dict(line.strip().split("=", 1) for line in f)

    @property
    def offers(self) -> bool:
        return any(c[:2] == ("release", "upload") and c[3].endswith("apps.json") for c in self.calls)

    @property
    def issue(self) -> str:
        return next((c[c.index("--body") + 1] for c in self.calls if c[:2] == ("issue", "create")), "")

    def said(self) -> tuple:
        return self.offers, self.tests.get("failed"), self.stopped


HAD = {**OFFERED, "published": True, "offered": OFFERED}

r = Run(HAD)
check("every test passes: offered", r.offers and r.out["held"] == "no" and r.state["published"], r.said())
check("... and the build before wasn't fetched", r.older_tried is None)
r = Run(HAD, fails=["t94"], older=["t94"])
check("Kioku changed, a test fails on both builds: offered", r.offers and r.out["held"] == "no", r.said())
check("... only that one was run on the build before", r.older_tried == ["t94"], r.older_tried)
notes = "- t94 (fails with the build before too)"
check("... and it is named in the log, on the run's page and in the release's notes", "::notice::t94: fails with the build before too" in r.log
      and notes in r.summary and notes in r.notes, (r.log, r.notes))
check("... with how many passed, and that it is offered", "Tests: 9 of 10 passed" in r.summary and "**Offered to the stores**" in r.summary, r.summary)
r = Run(HAD, fails=["t94", "t97"], older=["t97"])
check("a test that passes with the build before: held back", not r.offers and r.out["held"] == "yes" and r.tests["failed"]["t94"]["holds"]
      and not r.tests["failed"]["t97"]["holds"], r.said())
create = next(c for c in r.calls if c[:2] == ("release", "create") and c[2].startswith("kioku-"))
check("... a pre-release, and an issue that says which", "--prerelease" in create and "t94 (passes with the build before)" in r.issue, r.calls)
check("... and the run's page says so, with what went wrong", "**Held back.**" in r.summary and "t94 (passes with the build before)" in r.summary
      and "FAIL t94 is off" in r.summary and "31 of 32 passed" in r.summary and "FAIL t97 is off" not in r.summary, r.summary)
r = Run(HAD, fails=["t40"], older=["t40"])
check("one of the seven fails: held back, whatever the build before does", not r.offers and "has to pass" in str(r.tests["failed"])
      and r.older_tried is None, r.said())
r = Run(HAD, unfinished=["t94"], older=["t94"])
check("a test that didn't end in time: held back", not r.offers and r.tests["failed"]["t94"]["holds"], r.said())
r = Run(HAD, fails=["t94"], older_unfinished=["t94"])
check("... and one that didn't on the build before says nothing about it: held back", not r.offers, r.said())
r = Run(HAD, fails=["t94"], older=None)
check("the build before can't be fetched: the failure counts, and the page says why", not r.offers and "couldn't be tried" in r.summary
      and "no such file" in r.summary, (r.said(), r.summary))
r = Run(HAD, fails=["t50"], older=None)
check("... of a test known to fail too", not r.offers, r.said())
r = Run(HAD, moved=["reviewer.py: gone"])
check("a patch point moved: held back, though all tests pass", not r.offers and r.out["held"] == "yes" and "reviewer.py: gone" in r.summary, r.said())

# --- the kit changed ------------------------------------------------------------------------------------
r = Run(HAD, OLD, "kit2", fails=["t94"])
check("the kit changed, a test fails that didn't before: held back", not r.offers and r.tests["failed"]["t94"]["holds"], r.said())
check("... the build before has the same Kioku: not fetched to find that out", r.older_tried is None)
r = Run(HAD, OLD, "kit2", fails=["t50"])
check("... one that failed when the build before was published: offered, and named", r.offers and "t50 (failed when" in r.summary, r.said())
r = Run(HAD, NEW, "kit2", fails=["t50", "t94"], older=["t50", "t94"])
check("kit and Kioku changed: one that fails on both holds it back, if its name is new", not r.offers and r.tests["failed"]["t94"]["holds"]
      and not r.tests["failed"]["t50"]["holds"], r.said())
r = Run(HAD, NEW, "kit2", fails=["t50"])
check("... one that passes with the build before, known or not", not r.offers, r.said())

# --- what is kept from one build to the next ------------------------------------------------------------------
held = Run(HAD, OLD, "kit2", fails=["t94"])
check("held back: state.json still has what the source offers", held.state["published"] is False and held.state["offered"] == OFFERED, held.state)
r = Run(held.state, NEW, "kit2", fails=["t94"], older=["t94"])
check("... so a new Kioku build doesn't carry the kit's fault through", not r.offers, r.said())
anyway = Run(held.state, OLD, "kit2", fails=["t94"], PUBLISH_ANYWAY=True)
check("published anyway: offered, and the page says it was asked for", anyway.offers and "Asked for" in anyway.summary, anyway.summary)
check("... and its failure is a known one from then on", anyway.state["offered"]["failed"] == ["t94"] and anyway.state["offered"]["kit"] == "kit2"
      and Run(anyway.state, OLD, "kit3", fails=["t94"]).offers, anyway.state)
check("a known one that passes again is forgotten", Run(anyway.state, OLD, "kit3").state["offered"]["failed"] == [])
first = {k: v for k, v in OFFERED.items() if k != "failed"}  # (state.json up to -134)
check("the state.json of -134: only Kioku changed, fails on both: offered", Run({**first, "published": True}, fails=["t94"], older=["t94"]).offers)
check("... one that was held back doesn't say what is offered: the failure counts",
      not Run({**first, "published": False}, fails=["t94"], older=["t94"]).offers)
r = Run({}, fails=["t94"], older=None)
check("the first build of a copy: nothing to compare with, a failure counts", not r.offers, r.said())
r = Run(HAD, NEW, steps="publish")
check("the tests didn't run at all: held back", not r.offers and "The tests didn't run." in r.issue, r.issue)
r = Run({**HAD, "offered": {**OFFERED, "built": "20.134.9"}}, fails=["t94"])
check("the run that published a build, started again and failing: its release stays as it is", "left as it is" in r.stopped
      and not [c for c in r.calls if c[0] == "release"], (r.stopped, r.calls))

# --- only build and test ----------------------------------------------------------------------------------
same = {**OFFERED, "published": True}
r = Run(same, OLD, "kit1", steps="")
check("nothing new: no build", r.out["build"] == "no", r.out)
r = Run(same, OLD, "kit1", ONLY_TEST=True)
check("Only build and test: builds then too", r.out["build"] == "yes", r.out)
check("... and asks nothing of GitHub, not even if the publish step ran", r.calls == [], r.calls)
check("... its page says what would have come of it", "**Nothing was published.** This build would be offered." in r.summary, r.summary)
r = Run(same, NEW, "kit1", fails=["t94"], ONLY_TEST=True, PUBLISH_ANYWAY=True)
check("... also with Publish anyway ticked", r.calls == [] and "would be held back" in r.summary and r.out["held"] == "yes", (r.calls, r.summary))

# --- which releases go --------------------------------------------------------------------------------------
releases = [{"tagName": "source", "createdAt": "2026-12-01", "publishedAt": "2026-12-01", "isPrerelease": False}]
releases += [{"tagName": f"kioku-{n}", "createdAt": "2026-12-01", "publishedAt": f"2026-12-{day}", "isPrerelease": held}
             for n, day, held in (("a", 10, False), ("b", 11, False), ("c", 12, False), ("d", 13, True), ("e", 14, True), ("f", 15, True))]
releases.insert(3, {"tagName": "kioku-20.134.9", "createdAt": "2026-12-01", "publishedAt": "2026-12-16", "isPrerelease": False})
r = Run(HAD, releases=releases)
gone = sorted(c[2] for c in r.calls if c[:2] == ("release", "delete") and c[2] != "kioku-20.134.9")
check("offered: the two good builds before it stay, also behind three held back", gone == ["kioku-a", "kioku-d", "kioku-e", "kioku-f"], gone)
asked = next(c for c in r.calls if c[:2] == ("release", "list"))
check("... by when they were published, not by their commit's date", "publishedAt" in str(asked) and "isPrerelease" in str(asked), asked)
r = Run(HAD, fails=["t94"], releases=releases)
check("held back: nothing goes", not [c for c in r.calls if c[:2] == ("release", "delete") and c[2] != "kioku-20.134.9"], r.calls)

# --- a test folder ---------------------------------------------------------------------------------------------
import importlib  # noqa: E402

importlib.reload(tool)
with tempfile.TemporaryDirectory() as tmp:
    ipa = os.path.join(tmp, "x.ipa")
    with zipfile.ZipFile(ipa, "w") as z:
        z.writestr("Payload/Kioku.app/app_packages/anki/buildinfo.py", 'version = "26.11b1+fsrs7"\nbuildhash = "98"\n')
    asked, real_run = [], subprocess.run
    subprocess.run = lambda args, env, **k: asked.append((args, env)) or types.SimpleNamespace(returncode=0, stdout="")
    os.environ.update(GITHUB_OUTPUT="x", GH_TOKEN="x", ONLY_TEST="true", GITHUB_REPOSITORY="a/b")
    try:
        env, engine = tool.test_folder(ipa, os.path.join(tmp, "older"), "from.ipa")
    finally:
        subprocess.run = real_run
        for name in ("GITHUB_OUTPUT", "GH_TOKEN", "ONLY_TEST", "GITHUB_REPOSITORY"):
            del os.environ[name]
    app = os.path.join(tmp, "older", "app", "Payload", "Kioku.app")
    check("a build has a test folder of its own, with the engine of its own Anki", env["KIOKU_APP"] == app and os.path.isdir(app)
          and env["KIOKU_REAL"] == os.path.join(tmp, "older", "real") and env["KIOKU_IPA"] == "from.ipa"
          and asked[0][1]["ANKI_STOCK"] == "26.11b1" and "26.11b1" in engine, (env.get("KIOKU_APP"), engine))
    check("... and the tests get nothing of this run on GitHub", not [k for k in env if k.startswith(("GITHUB_", "GH_")) or k in tool.ASKED])

# --- run.py: made-up tests in a folder of their own ------------------------------------------------------------------
MADE_UP = {
    "t1_ok": "print('ok')",
    "t2_bad": "print('FAIL it is'); raise SystemExit(1)",
    "t3_hangs": "import subprocess, sys, time\np = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
                "print('child', p.pid, flush=True)\ntime.sleep(60)",
    "t4_once": "import os\nif not os.path.exists('been'):\n    open('been', 'w').close()\n    raise SystemExit('the first time')",
    "t5_exit": "import os, signal\nprint('3 of 3 checks', flush=True)\nos.kill(os.getpid(), signal.SIGSEGV)",
    "t6_crash": "import os, signal\nprint('ok one', flush=True)\nos.kill(os.getpid(), signal.SIGSEGV)",
}


def run_py(folder: str, *args: str) -> tuple[dict, str, float]:
    out, started = os.path.join(folder, "out"), time.monotonic()
    said = subprocess.run([sys.executable, os.path.join(folder, "run.py"), "--out", out, *args], capture_output=True, text=True)
    with open(os.path.join(out, "results.json"), encoding="utf-8") as f:
        return {**json.load(f), "exit": said.returncode}, said.stdout, time.monotonic() - started


def alive(pid: int) -> bool:
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8") as f:
            return f.read().rpartition(")")[2].split()[0] != "Z"
    except OSError:
        return False


with tempfile.TemporaryDirectory() as tmp:
    shutil.copy(os.path.join(HERE, "paths.py"), tmp)
    with open(os.path.join(tmp, "run.py"), "w", encoding="utf-8") as f:  # (its own places at the processors: this test has one already)
        f.write(read("test", "run.py").replace('os.path.join("/tmp", "kioku-test-slots")', repr(os.path.join(tmp, "slots"))))
    for name, text in MADE_UP.items():
        with open(os.path.join(tmp, f"{name}.py"), "w", encoding="utf-8") as f:
            f.write(text)
    got, said, took = run_py(tmp, "--limit", "5")
    check("run.py: what passed, and what only by itself", got["passed"] == ["t1_ok", "t4_once", "t5_exit"] and got["alone"] == ["t4_once"], (got, said))
    check("... a crash at the exit, after the result, is none; one before it is", "t6_crash" in got["failed"], got)
    check("... one that hangs is stopped and failed, and the others go on", got["failed"] == ["t2_bad", "t3_hangs", "t6_crash"] and got["exit"] == 1
          and "no end after 5 seconds" in said and took < 40, (got, said, took))
    with open(os.path.join(tmp, "out", "t3_hangs.log"), encoding="utf-8") as f:
        child = int(re.search(r"child (\d+)", f.read())[1])
    check("... with what it had started", not alive(child))
    check("... the first try's words stay beside the second's", os.path.exists(os.path.join(tmp, "out", "t2_bad.first.log")))
    got, said, took = run_py(tmp, "--total", "2", "-j", "1", "t3_hangs", "t1_ok")
    check("the time for all is up: nothing starts any more, and what was cut off isn't called a failure",
          sorted(got["unfinished"] + got["passed"]) == ["t1_ok", "t3_hangs"] and "t3_hangs" in got["unfinished"] and not got["failed"]
          and got["exit"] == 1 and took < 20, (got, said, took))

# --- the workflow -----------------------------------------------------------------------------------------------
flow = read(".github", "workflows", "build.yml")
steps = {s.split("\n")[0].removeprefix("name: "): s for s in re.split(r"\n      - ", flow.split("steps:\n", 1)[1])}
check("the workflow: publishing is skipped with Only build and test", re.search(r"only_test:\n +description: Only build and test", flow)
      and "inputs.only_test != true" in steps["Publish"], list(steps))
keep = steps.get("Keep what the tests said", "")
check("... then, and when a build is held back, the logs are kept for a week", "always()" in keep and "inputs.only_test == true" in keep
      and "held != 'no'" in keep and "out/tests" in keep and "retention-days: 7" in keep, keep)
test = steps["Test against the new build's Anki code"]
check("... the tests don't get GitHub's token, and have an end", "token" not in test.lower() and "timeout-minutes:" in test, test)
minutes = int(re.search(r"timeout-minutes: (\d+)", test)[1])
check("... which leaves room for what the tool allows itself, within the hour", (tool.TEST_TOTAL + tool.OLDER_TOTAL) / 60 + 5 <= minutes <= 50, minutes)
check("... every action is GitHub's own, at a version", set(re.findall(r"uses: ([\w-]+)/", flow)) == {"actions"}
      and all(re.fullmatch(r"[\w/-]+@v\d+", u) for u in re.findall(r"uses: (\S+)", flow)), re.findall(r"uses: (\S+)", flow))
needs = [line.split("#")[0].strip() for line in read("test", "requirements.txt").splitlines() if line.split("#")[0].strip()]
check("what the tests need from PyPI is in one list, each at a version", "playwright==" in str(needs) and "PyQt6==" in str(needs)
      and all(re.fullmatch(r"[\w-]+==[\w.]+", n) for n in needs) and "requirements.txt" in flow and "requirements.txt" in read("test", "make_real.sh"), needs)

# --- the same on every computer ----------------------------------------------------------------------------------
fonts = read("test", "env", "fonts.conf")
check("the letters on GitHub are this computer's: Inter, which env/fonts.conf makes the usual font", "fonts-inter" in flow
      and "cp test/env/fonts.conf ~/.config/fontconfig/" in flow and "<family>sans-serif</family><prefer><family>Inter<" in fonts)
check("the essential tests are there", all(os.path.isfile(os.path.join(HERE, f"{t}.py")) for t in tool.ESSENTIAL) and len(tool.ESSENTIAL) == 7)

print(f"{N[0] - len(FAILS)} of {N[0]} passed")
if FAILS:
    print("failed:", *FAILS, sep="\n  ")
sys.exit(1 if FAILS else 0)
