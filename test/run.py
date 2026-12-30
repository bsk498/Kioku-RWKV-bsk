#!/usr/bin/env python3
"""Runs the kit's tests, several at a time, each in a process of its own.

    python3 test/run.py                  # all of them
    python3 test/run.py t94 t127_core    # some
    python3 test/run.py -j 2 --out DIR   # two at a time; the logs into DIR (default: out/test)

What they need is in test/README.md. The slowest go first (by the last run's times), so the last minutes aren't
one long test alone. Runs in several copies of the repository at once share the machine: no more than a test for each
processor in all, since many tests measure time. One that fails is run once more by itself before it counts, and is named
either way.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import fcntl
import glob
import json
import os
import subprocess
import sys
import tempfile
import time

import paths  # noqa: F401  (says where the app is to the tests started here)

HERE = os.path.dirname(os.path.abspath(__file__))
CPUS = os.cpu_count() or 2
SLOTS = os.path.join("/tmp", "kioku-test-slots")
NEEDS_KIOKUS_SOURCE = {"t57_watcher", "t57_remeasure"}  # a checkout of Kioku itself beside this one
ARGS = {"t57_toggles": ["../custom"], "t57_bars": ["../custom"]}


@contextlib.contextmanager
def slot():
    """One of as many places as there are processors, for all runs on this computer."""
    os.makedirs(SLOTS, exist_ok=True)
    files = [open(os.path.join(SLOTS, str(n)), "w") for n in range(CPUS)]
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


def run(name: str, out: str) -> tuple[int | str, float]:
    """(exit code, seconds) of one test; what it says is in out/name.log."""
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("UI39_SCREEN", None)
    with slot(), tempfile.TemporaryDirectory(prefix="kt_", ignore_cleanup_errors=True) as tmp:
        env["TMPDIR"], started = tmp, time.monotonic()
        with open(os.path.join(out, f"{name}.log"), "w", encoding="utf-8") as log:
            try:
                code: int | str = subprocess.run([sys.executable, f"{name}.py", *ARGS.get(name, [])], cwd=HERE, env=env, stdout=log,
                                                 stderr=subprocess.STDOUT, timeout=900, start_new_session=True).returncode
            except subprocess.TimeoutExpired:
                code = "no end after 15 minutes"
        return code, time.monotonic() - started


def main() -> int:
    ask = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ask.add_argument("names", nargs="*")
    ask.add_argument("-j", type=int, default=CPUS)
    ask.add_argument("--out", default=os.path.join(HERE, "..", "out", "test"))
    asked = ask.parse_args()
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
    failed, twice = [], []
    with concurrent.futures.ThreadPoolExecutor(max(1, asked.j)) as pool:
        jobs = {pool.submit(run, n, out): n for n in names}
        for job in concurrent.futures.as_completed(jobs):
            name, (code, seconds) = jobs[job], job.result()
            times[name] = round(seconds, 1)
            if code:
                failed.append(name)
            print(f"{'ok  ' if not code else 'FAIL'} {name} ({seconds:.0f} s){f': {code}' if code not in (0, 1) else ''}", flush=True)
    for name in list(failed):
        if not run(name, out)[0]:
            failed.remove(name)
            twice.append(name)
    with open(times_file, "w", encoding="utf-8") as f:
        json.dump(times, f, indent=0, sort_keys=True)
    if twice:
        print("passed only alone:", ", ".join(sorted(twice)))
    print(f"{len(names) - len(failed)} of {len(names)} passed" + (f"; failed: {', '.join(sorted(failed))}; logs in {out}" if failed else ""))
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
