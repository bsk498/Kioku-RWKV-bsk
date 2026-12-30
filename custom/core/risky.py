"""A call that could end the app, where nothing here could catch it: WebKit answers some mistakes that way.

A small file in Kioku's Documents counts the tries that haven't come to an end. A start that finds MOST_TRIES of them
leaves the call out, for this build on this version of iOS; once it has worked, the counting is over.
"""

from __future__ import annotations

import logging
import os

from . import safestart

logger = logging.getLogger(__name__)

MOST_TRIES = 2  # (one can be a start that iOS or a swipe ended just then)


class Risky:
    def __init__(self, file: str, without: str) -> None:
        self.file = file
        self.without = without  # what is so when it is left out, for the log
        self.works = False
        self._before: int | None = None  # the tries of earlier starts, once they were looked up

    def allowed(self) -> bool:
        if self._before is None:
            self._before = self._read()
            if self._before >= MOST_TRIES:
                logger.warning("%s: Kioku ended at this step before", self.without)
        return self.works or self._before < MOST_TRIES

    def begin(self) -> bool:
        """Just before the call. False: the try can't be noted, so it isn't made."""
        return self.works or self._write((self._before or 0) + 1)

    def no_crash(self) -> None:
        """The try is over. It showed nothing, but the app is still there."""
        if not self.works:
            self._write(self._before or 0)

    def worked(self) -> None:
        self.works = True
        self._write("good")

    @property
    def _path(self) -> str:
        return os.path.join(safestart.documents_dir(), self.file)

    def _read(self) -> int:
        try:
            with open(self._path, encoding="utf-8") as f:
                build, _, state = f.read().rpartition(" ")
        except (OSError, ValueError):
            return 0
        if build != safestart.key():
            return 0
        self.works = self.works or state == "good"
        return int(state) if state.isdigit() else 0

    def _write(self, state: object) -> bool:
        try:
            with open(self._path, "w", encoding="utf-8") as f:
                f.write(f"{safestart.key()} {state}")
            return True
        except OSError:
            logger.exception("the try can't be noted")
            return False
