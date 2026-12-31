"""Tools → Remaining Time → Dashboard: a window of tabs with charts, and the settings.

window.py is the window and what its page asks for, page.py the page around the tabs. Each tab is a module
that makes HTML: session_tab, days_tab, hours_tab, speed_tab (with cards_part and decks_part), accuracy_tab (with
replay_part) and rwkv_tab (with predictor_part and loads_part).
"""

from __future__ import annotations

from .window import Dashboard

__all__ = ["Dashboard"]
