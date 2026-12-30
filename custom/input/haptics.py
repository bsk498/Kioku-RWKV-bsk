"""Light taps of the Taptic Engine: a card graded (`grade_tick`) or turned (`flip_tick`), an answer undone
(`feedback_ticks`). Preferences › Phone › Gestures.
"""

from __future__ import annotations

import sys
from typing import Any

from ..config import on
from ..core import guard, state

LIGHT, MEDIUM, SOFT = 0, 1, 3  # UIImpactFeedbackStyle

_generators: dict[int, Any] = {}


@guard.safe(None)
def impact(style: int, key: str) -> None:
    """One tap, if its switch is on."""
    if sys.platform != "ios" or not on(key):
        return
    generator = _generators.get(style)
    if generator is None:
        from rubicon.objc import ObjCClass

        generator = _generators[style] = ObjCClass("UIImpactFeedbackGenerator").alloc().initWithStyle_(style)
    generator.impactOccurred()
    generator.prepare()  # the next one comes without a delay


def _graded(*_args: Any) -> None:
    impact(LIGHT, "grade_tick")


def _turned(*_args: Any) -> None:
    impact(SOFT, "flip_tick")


def _undone(*_args: Any) -> None:
    if state.reviewing():
        impact(MEDIUM, "feedback_ticks")


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.reviewer_did_answer_card.append(_graded)
    gui_hooks.reviewer_did_show_answer.append(_turned)
    gui_hooks.state_did_undo.append(_undone)
