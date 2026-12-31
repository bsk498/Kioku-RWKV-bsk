#!/usr/bin/env python3
"""Runs the kit's tests, several at a time, each in a process of its own.

    python3 test/run.py                  # all of them
    python3 test/run.py t94 t127_core    # some
    python3 test/run.py -j 2 --out DIR   # two at a time; the logs into DIR (default: out/test)

What they need is in test/README.md. The slowest go first (by the last run's times), so the last minutes aren't
one long test alone. Runs in several copies of the repository at once share the machine: no more than a test for each
processor in all, since many tests measure time. One that fails is run once more by itself before it counts, and is named
either way (DIR/name.first.log is what it said the first time). DIR/results.json has the names: passed, alone (only by
itself), failed, unfinished (--total was up before they ended, or before a failed one could be repeated).
"""
from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import fcntl
import glob
import json
import math
import os
import re
import signal
import subprocess
import sys
import tempfile
import time

import paths  # noqa: F401  (says where the app is to the tests started here)

HERE = os.path.dirname(os.path.abspath(__file__))
CPUS = os.cpu_count() or 2
SLOTS = os.path.join("/tmp", "kioku-test-slots")
NEEDS_KIOKUS_SOURCE = {"t57_watcher", "t57_remeasure"}  # a checkout of Kioku itself beside this one
LIMIT = 900  # seconds one test may take
NO_TIME = "the time for all was up"
ARGS = {"t57_toggles": ["../custom"], "t57_bars": ["../custom"]}


@contextlib.contextmanager
def slot():
    """One of as many places as there are processors, for all runs on this computer."""
    os.makedirs(SLOTS, exist_ok=True)
    # (only opened to read: another user's run may have made them)
    files = [open(os.open(os.path.join(SLOTS, str(n)), os.O_RDONLY | os.O_CREAT, 0o666)) for n in range(CPUS)]
    try:
        while True:
            for f in files:
                with contextlib.suppress(BlockingIOError):
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    yield
                    return
            time.sleep(0.2)
    finally:
        for f in files:
            f.close()


_RESULT = re.compile(r"(?:t\w+: )?(\d+)(?: of |/)(\d+)\b")


def passed(code: int | str, text: str) -> bool:
    """Exit code 0; or the segmentation fault Qt's offscreen platform sometimes has as Python ends, once the test
    printed its result ("OK", "t42: ok", "55 of 55 checks", "57/57") with no FAIL line."""
    if code == 0:
        return True
    lines = [line.strip() for line in text.splitlines()]
    if code not in (-11, 139) or any(line.startswith("FAIL") for line in lines):
        return False
    results = [_RESULT.match(line) for line in lines]
    return any(line == "OK" or line.endswith(": ok") or (r and r[1] == r[2]) for line, r in zip(lines, results))


def run(name: str, out: str, limit: float = LIMIT, until: float = math.inf) -> tuple[int | str, float]:
    """(0 or what went wrong, seconds) of one test, which gets limit seconds, but none after until (time.monotonic());
    what it says is in out/name.log."""
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("UI39_SCREEN", None)
    path = os.path.join(out, f"{name}.log")
    with slot(), tempfile.TemporaryDirectory(prefix="kt_", ignore_cleanup_errors=True) as tmp:
        env["TMPDIR"], started = tmp, time.monotonic()
        if started >= until:
            return NO_TIME, 0
        with open(path, "w", encoding="utf-8") as log:
            test = subprocess.Popen([sys.executable, f"{name}.py", *ARGS.get(name, [])], cwd=HERE, env=env, stdout=log,
                                    stderr=subprocess.STDOUT, start_new_session=True)
            try:
                code: int | str = test.wait(min(limit, until - started))
            except subprocess.TimeoutExpired:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(test.pid, signal.SIGKILL)  # (with the browser it started)
                test.wait()
                code = f"no end after {time.monotonic() - started:.0f} seconds"
                log.write(f"\n{code}\n")
    if code not in (0, 1):
        with open(path, "r+", encoding="utf-8", errors="replace") as log:
            if passed(code, log.read()):
                log.write(f"(then exit code {code}, after its result)\n")
                code = 0
    return code, time.monotonic() - started


def main() -> int:
    ask = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ask.add_argument("names", nargs="*")
    ask.add_argument("-j", type=int, default=CPUS)
    ask.add_argument("--out", default=os.path.join(HERE, "..", "out", "test"))
    ask.add_argument("--limit", type=float, default=LIMIT, help="seconds one test may take (default: %(default)s)")
    ask.add_argument("--total", type=float, default=math.inf, help="seconds for all of them (default: no end)")
    asked = ask.parse_args()
    until = time.monotonic() + asked.total
    out = os.path.abspath(asked.out)
    os.makedirs(out, exist_ok=True)
    names = [os.path.basename(n).removesuffix(".py") for n in asked.names]
    if not names:
        names = [os.path.basename(p)[:-3] for p in glob.glob(os.path.join(HERE, "t[0-9]*.py"))]
        names = [n for n in names if n not in NEEDS_KIOKUS_SOURCE]
        print("left out, they need Kioku's source:", ", ".join(sorted(NEEDS_KIOKUS_SOURCE)))
    times_file, times = os.path.join(out, "times.json"), {}
    with contextlib.suppress(OSError, ValueError):
        with open(times_file, encoding="utf-8") as f:
            times = json.load(f)
    names.sort(key=lambda n: (-times.get(n, 1e9), n))
    failed, alone, unfinished = [], [], []
    with concurrent.futures.ThreadPoolExecutor(max(1, asked.j)) as pool:
        jobs = {pool.submit(run, n, out, asked.limit, until): n for n in names}
        for job in concurrent.futures.as_completed(jobs):
            name, (code, seconds) = jobs[job], job.result()
            if code != NO_TIME:
                times[name] = round(seconds, 1)
            if code:
                (unfinished if code == NO_TIME else failed).append(name)
            print(f"{'ok  ' if not code else 'FAIL'} {name} ({seconds:.0f} s){f': {code}' if code not in (0, 1) else ''}", flush=True)
    for name in list(failed):
        os.replace(os.path.join(out, f"{name}.log"), os.path.join(out, f"{name}.first.log"))
        code, _seconds = run(name, out, asked.limit, until)
        if code in (0, NO_TIME):
            failed.remove(name)
            (unfinished if code else alone).append(name)
    done = [n for n in names if n not in failed and n not in unfinished]
    with open(times_file, "w", encoding="utf-8") as f:
        json.dump(times, f, indent=0, sort_keys=True)
    with open(os.path.join(out, "results.json"), "w", encoding="utf-8") as f:
        said = {"passed": done, "alone": alone, "failed": failed, "unfinished": unfinished}
        json.dump({k: sorted(v) for k, v in said.items()}, f, indent=0)
    if alone:
        print("passed only alone:", ", ".join(sorted(alone)))
    if unfinished:
        print(f"{NO_TIME}:", ", ".join(sorted(unfinished)))
    print(f"{len(done)} of {len(names)} passed" + (f"; failed: {', '.join(sorted(failed))}; logs in {out}" if failed else ""))
    return len(done) < len(names)


if __name__ == "__main__":
    sys.exit(main())
