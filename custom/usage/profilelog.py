"""Documents/kioku-profile.log, where Profiling writes (the Files app shows it)."""

from __future__ import annotations

import os
import time

FILE = "kioku-profile.log"


def write(line: str) -> None:
    import kioku_platform as platform

    try:
        with open(os.path.join(platform.documents_dir(), FILE), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + line + "\n")
    except OSError:
        pass
