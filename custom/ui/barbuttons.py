"""The buttons of title bars and of the kit's page headers: Back as a chevron alone, text buttons as glass capsules.

What a button looks like is in web/ui/titlebars.css and page.css, by the properties given here.
"""

from __future__ import annotations

from aqt.qt import QIcon, QPushButton, QSize, QSizePolicy, Qt

from ..core.state import is_night
from .look import NO_LIMIT
from .pictures import pixmap
from .sheets import polish

GLASS = "kcGlass"  # a round glass button
CAPSULE = "kcCapsule"
CHEVRON = "kcChevronBack"


def glass_back(button: QPushButton, night: bool | None = None) -> None:
    """A back button as a chevron alone in the accent, with no circle behind it."""
    night = is_night() if night is None else night
    button.setText("")
    button.setIcon(QIcon(pixmap("back", night)))
    button.setIconSize(QSize(12, 21))
    button.setProperty(GLASS, False)
    button.setProperty(CHEVRON, True)
    button.setFixedSize(44, 44)
    polish(button)
    button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    button.setToolTip("Back")
    button.setAccessibleName("Back")


def text_back(button: QPushButton, text: str) -> None:
    """The back button as Kioku has it: its text, at its own size."""
    button.setProperty(GLASS, False)
    button.setProperty(CHEVRON, False)
    button.setIcon(QIcon())
    button.setIconSize(QSize(16, 16))
    button.setMinimumSize(0, 0)
    button.setMaximumSize(NO_LIMIT, NO_LIMIT)
    button.setText(text)
    button.setToolTip("")
    button.setAccessibleName("")
    polish(button)


def capsule(button: QPushButton) -> None:
    """A text button in the bar as a glass capsule."""
    button.setProperty(CAPSULE, True)
    button.setFlat(True)
    button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    button.setFixedHeight(42)
    polish(button)


def text_button(button: QPushButton) -> None:
    """A capsule as Kioku has it again."""
    button.setProperty(CAPSULE, False)
    button.setMinimumHeight(0)
    button.setMaximumHeight(NO_LIMIT)
    polish(button)
