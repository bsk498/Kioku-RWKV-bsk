"""The style sheet of the windows the kit makes over: the pages' rules (ui/sheets.py), and here what those windows have
more of (button boxes, segments, tabs, lists, text boxes; the wide button, search fields, prompts, Browse's table)."""

from __future__ import annotations

from ..ui import look, sheets


def page(night: bool) -> str:
    """For a window of rows: Anki's, and add-ons' own."""
    return sheets.page(night) + _controls(night)


def _controls(night: bool) -> str:
    c = look.palette(night)
    seg_bg = "#2c2c2e" if night else "#e7e7ec"
    seg_on = "#5b5b5f" if night else "#ffffff"
    # a grey capsule on the grey page: in light iOS's fill, as the cards' grey hardly shows on it
    grey = c["field"] if night else c["fill"]
    grey_pressed = c["pressed"] if night else "#d1d1d6"
    # (each state is named: the pages' rule for a plain button in that state outweighs a bare QDialogButtonBox
    # QPushButton)
    return f"""
QDialogButtonBox QPushButton, QDialogButtonBox QPushButton:focus, QDialogButtonBox QPushButton:hover,
QDialogButtonBox QPushButton:default {{ background: {grey}; color: {c["fg"]}; border: none; border-radius: 21px;
  min-height: 42px; max-height: 42px; padding: 0 20px; font-size: 17px; font-weight: 500; }}
QDialogButtonBox QPushButton:pressed {{ background: {grey_pressed}; }}
QDialogButtonBox QPushButton[kcProminent="true"] {{ background: {c["accent"]}; color: #ffffff; font-weight: 600; }}
QDialogButtonBox QPushButton[kcProminent="true"]:pressed {{ background: {c["accent"]}; color: rgba(255,255,255,0.7); }}
QDialogButtonBox QPushButton[kcPlain="true"] {{ background: transparent; color: {c["accent"]}; padding: 0 6px; }}
QDialogButtonBox QPushButton:disabled {{ color: {c["faint"]}; }}
QFrame#kcSegments {{ background: {seg_bg}; border-radius: 17px; min-height: 34px; max-height: 34px; }}
QPushButton#kcSegment {{ background: transparent; border: none; border-radius: 15px; color: {c["fg"]};
  font-size: 14px; font-weight: 500; min-height: 30px; max-height: 30px; padding: 0 14px; margin: 2px; }}
QPushButton#kcSegment:checked {{ background: {seg_on}; font-weight: 600; }}
QPlainTextEdit, QTextEdit {{ background: {c["card"]}; color: {c["fg"]}; border: none; border-radius: 16px;
  padding: 10px; font-size: 15px; selection-background-color: {c["accent"]}; }}
QTabWidget::pane {{ border: none; top: 0; background: transparent; padding: 0; margin: 0; }}
QTabBar {{ qproperty-drawBase: 0; }}
QTabBar::tab {{ background: {seg_bg}; color: {c["fg"]}; border: none; font-size: 14px; padding: 7px 18px;
  margin: 0 0 10px 0; }}
QTabBar::tab:first {{ border-top-left-radius: 15px; border-bottom-left-radius: 15px; }}
QTabBar::tab:last {{ border-top-right-radius: 15px; border-bottom-right-radius: 15px; }}
QTabBar::tab:selected {{ background: {seg_on}; font-weight: 600; border-radius: 15px; }}
QListWidget, QTreeWidget, QTableWidget, QListView, QTreeView {{ background: {c["card"]}; color: {c["fg"]};
  border: none; border-radius: 16px; font-size: 17px; outline: none; }}
QSlider::groove:horizontal {{ height: 6px; background: {c["off"]}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{ height: 6px; background: {c["accent"]}; border-radius: 3px; }}
QSlider::handle:horizontal {{ background: #ffffff; border: 1px solid {c["glass_rim"]}; width: 37px; height: 24px;
  margin: -9px 0; border-radius: 12px; }}
QRadioButton {{ font-size: 17px; color: {c["fg"]}; spacing: 10px; min-height: 34px; }}
QPushButton#kcNav QLabel[kcGreyed="true"] {{ color: {c["sub"]}; }}
"""


def search_ground(night: bool) -> str:
    return "#1c1c1e" if night else "#e3e3e8"


def extra(night: bool) -> str:
    """Anki's windows, after page(); on Browse, which keeps Anki's own rules, this alone."""
    c = look.palette(night)
    # (the wide button in each state too: _controls' grey for a focused or default one weighs more than a bare rule)
    return f"""
QPushButton[kcWide="true"], QPushButton[kcWide="true"]:default, QPushButton[kcWide="true"]:focus,
QPushButton[kcWide="true"]:hover {{ background: {c["accent"]}; color: #ffffff; border: none; border-radius: 25px;
  min-height: 50px; max-height: 50px; padding: 0 22px; font-size: 17px; font-weight: 600; }}
QPushButton[kcWide="true"]:pressed {{ background: {c["accent"]}; color: rgba(255,255,255,0.65); }}
QPushButton[kcWide="true"]:disabled {{ background: {c["off"]}; color: {c["faint"]}; }}
QLineEdit[kcSearch="true"] {{ background: {search_ground(night)}; color: {c["fg"]}; border: none; border-radius: 19px;
  min-height: 38px; max-height: 38px; padding: 0 12px 0 4px; font-size: 17px;
  selection-background-color: {c["accent"]}; }}
QListWidget[kcList="true"], QListView[kcList="true"] {{ background: {c["card"]}; border: none; border-radius: 26px;
  padding: 0; outline: none; }}
QLabel[kcAlertTitle="true"] {{ font-size: 17px; font-weight: 600; color: {c["fg"]}; }}
QLabel[kcAlertText="true"] {{ font-size: 15px; color: {c["fg"]}; }}
QLineEdit[kcAlertField="true"] {{ background: {c["field"]}; color: {c["fg"]}; border: none; border-radius: 12px;
  min-height: 40px; max-height: 40px; padding: 0 12px; font-size: 17px;
  selection-background-color: {c["accent"]}; }}
QDialogButtonBox[kcAlertButtons="true"] QPushButton {{ min-width: 0px; }}
QSpinBox[kcLead="true"] {{ color: {c["fg"]}; font-size: 17px; }}
QPushButton[kcChooser="true"], QPushButton[kcChooser="true"]:hover, QPushButton[kcChooser="true"]:focus {{
  background: transparent; border: none; color: {c["sub"]};
  font-size: 17px; text-align: right; padding: 0; min-height: 44px; outline: none; }}
QLabel[kcSectionLabel="true"] {{ color: {c["sub"]}; font-size: 17px; font-weight: 600; padding: 8px 16px 0 16px; }}
QPushButton[kcChooser="true"]:pressed {{ color: {c["faint"]}; }}
QTableView[kcTable="true"] {{ font-size: 15px; background: {c["card"]}; border: none; gridline-color: {c["sep"]};
  outline: none; }}
QTableView[kcTable="true"] QHeaderView::section {{ background: {c["bg"]}; color: {c["sub"]}; border: none;
  border-bottom: 1px solid {c["sep"]}; padding: 6px 8px; font-size: 13px; font-weight: 600; }}
"""


def search_box(night: bool) -> str:
    """Browse's search box, an editable combo box, as a search field. On the box itself: Anki's rules for line edits (a
    white box, a blue frame while typing) are more specific than a window's. Its drop-down has a clear background, or
    Qt's grey button squares off the field's right end."""
    c = look.palette(night)
    return f"""
QComboBox {{ background: {search_ground(night)}; color: {c["fg"]}; border: none; border-radius: 19px;
  min-height: 38px; max-height: 38px; padding: 0 8px 0 6px; font-size: 17px; }}
QComboBox::drop-down {{ border: none; background: transparent; width: 28px; }}
QComboBox QLineEdit, QComboBox QLineEdit:focus {{ background: transparent; border: none;
  color: {c["fg"]}; font-size: 17px; padding: 0; selection-background-color: {c["accent"]}; }}
"""
