"""The sizes, in px. Where the pointer is a finger the targets are larger and the panel follows iOS 26's settings, as
Kioku's own settings screens do; on a computer it has the same shapes at desktop sizes."""

from __future__ import annotations

from ..device import TOUCH

ROW_H = 52 if TOUCH else 40
NAV_H = 44 if TOUCH else 34  # a page in the list at the side
CTRL_H = 32 if TOUCH else 24  # steppers, key boxes
SEG_H = 34 if TOUCH else 24  # segmented controls
SWITCH_W, SWITCH_H = (63, 28) if TOUCH else (40, 22)
KNOB_W, KNOB_H = (37, 24) if TOUCH else (24, 18)  # the switch's knob is a capsule too
STEP_W = 94 if TOUCH else 68  # the − | + capsule
PAD = 16 if TOUCH else 14  # left and right inside a group
RADIUS = 26 if TOUCH else 14  # a group's corners
# between groups: on a phone those of the kit's own pages (a group 20 under the one above, a heading's text 22)
GAP = 20 if TOUCH else 18
HEAD_TOP = 2 if TOUCH else 0
TEXT = 17 if TOUCH else 13  # a row's name and value
SMALL = 13 if TOUCH else 11  # second lines and notes
HEAD = 17 if TOUCH else 13  # a group's heading
BADGE = 30 if TOUCH else 22  # the coloured squares by the pages' names
WIDE_AT = 640  # the panel's width from which the list of pages is beside the page
SIDEBAR_W = 226
MAX_W = 620  # the widest a page's column of groups gets
