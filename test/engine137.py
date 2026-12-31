"""The stock engine under the app's own Python: the fork numbers its calls in its own way, so they are asked for by name. (As
main135.py does it, for a test with a collection and no window.)

    import engine137; engine137.by_name()        # before the collection is opened
"""

from __future__ import annotations

import os
import re

import paths


def _numbers(path: str) -> dict[str, tuple[int, int]]:
    out: dict[str, tuple[int, int]] = {}
    name = ""
    for line in open(path, encoding="utf-8"):
        if m := re.match(r"\s+def (\w+)_raw\(", line):
            name = m[1]
        if m := re.search(r"_run_command\((\d+), (\d+)", line):
            out[name] = (int(m[1]), int(m[2]))
    return out


def by_name() -> None:
    """What the stock one doesn't know is answered with nothing."""
    import anki._backend_generated
    from anki._backend import RustBackend

    fork = {numbers: name for name, numbers in _numbers(anki._backend_generated.__file__).items()}
    stock = _numbers(os.path.join(paths.REAL, "wheel", "anki", "_backend_generated.py"))
    run = RustBackend._run_command

    def by_its_name(self, service, method, data):
        to = stock.get(fork.get((service, method)))
        return run(self, *to, data) if to else b""

    RustBackend._run_command = by_its_name
