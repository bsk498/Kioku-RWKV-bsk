"""The log of predictions: for every answer, the R shown and whether you passed (user_files/predictions.json).

The pass predictor learns from it, and the dashboard and Kioku's RWKV page draw their calibration from it.
Reading and writing the rows kept takes up to a tenth of a second on a phone, so an answer's rows are written
on a thread of their own. One writer at a time, and a read waits for a write under way.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from typing import NamedTuple

from .files import read_json, read_text, save_json, save_text, user_file

PREDICTIONS_FILE = user_file("predictions.json")
KEEP = 20000

_lock = threading.Lock()


class Prediction(NamedTuple):
    """One row, in the file's order."""

    at: int
    r: float | None  # RWKV's R as the card was flipped, else as it was shown
    passed: bool
    kind: str
    load_ms: float | None
    p_again: float | None
    predicted: float | None  # the chance to pass shown before the answer
    r_before: float | None  # R as the card was shown

    @classmethod
    def read(cls, row: list) -> Prediction | None:
        """A row of the file. Those of earlier versions are shorter; None without the first four values."""
        return cls(*row[:8], *(None,) * (8 - len(row))) if len(row) >= 4 else None

    @property
    def r_unflipped(self) -> float | None:
        """R before the flip, or the only one there is."""
        return self.r if self.r_before is None else self.r_before


def _read() -> list:
    rows = read_json(PREDICTIONS_FILE)
    return rows if isinstance(rows, list) else []


def _write(new_rows: list) -> None:
    """The rows put behind the others as text: turning 20,000 rows into lists and back is two calls that hold up every
    other thread, the screen's too."""
    if not new_rows:
        return
    text = _with(read_text(PREDICTIONS_FILE) or "", new_rows)
    if text is not None:
        save_text(PREDICTIONS_FILE, text)
    else:
        save_json(PREDICTIONS_FILE, (_read() + new_rows)[-KEEP:])


def _with(text: str, new_rows: list) -> str | None:
    """The file's text with these rows too, and without the oldest over KEEP: what json.dumps would give. None: it
    isn't a list with rows that stay. (No value of a row has a bracket in it.)"""
    rows = text.count("[") - 1
    drop = max(0, rows + len(new_rows) - KEEP)
    if not (text.startswith("[[") and text.endswith("]]")) or drop >= rows:
        return None
    start = 1
    for _ in range(drop):
        start = text.index("[", start + 1)
    return f"[{text[start:-1]}, {json.dumps(new_rows)[1:]}"


def load_predictions() -> list[list]:
    with _lock:
        return _read()


def logged_after(at: int, most: int) -> int:
    """How many rows came after this time, up to `most`: from the file's end, the only part that is read."""
    try:
        with open(PREDICTIONS_FILE, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 200 * most))  # (a row is some 70 characters)
            rows = f.read().decode("ascii", "replace").split("[")[-most:]
        return sum(int(row.split(",", 1)[0]) > at for row in rows if row[:1].isdigit())
    except Exception:
        return 0


def save_predictions(new_rows: list) -> None:
    with _lock:
        _write(new_rows)


def save_in_background(new_rows: list) -> None:
    _in_background(lambda: _write(new_rows))


def take_back(at: int) -> None:
    """The answer of this second was undone after its row was written: the row goes."""

    def write() -> None:
        text = read_text(PREDICTIONS_FILE) or ""
        start = text.rfind(f"[{at},")
        if start < 0:
            return
        end = text.index("]", start) + 1
        before, after = text[:start].rstrip(", "), text[end:].lstrip(", ")
        save_text(PREDICTIONS_FILE, before + (", " if before != "[" and after != "]" else "") + after)

    _in_background(write)


def _in_background(work: Callable[[], None]) -> None:
    """The lock is taken here, before the thread starts: whoever reads next gets the file as this leaves it."""
    _lock.acquire()

    def run() -> None:
        try:
            work()
        finally:
            _lock.release()

    try:
        threading.Thread(target=run, daemon=True).start()
    except Exception:  # no thread to be had
        run()
