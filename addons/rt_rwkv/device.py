"""Whether the add-on runs on a phone, whose dashboard and settings have iOS's look instead of the desktop's."""

from __future__ import annotations

import os
import sys

TOUCH = sys.platform == "ios" or bool(os.environ.get("RT_RWKV_TOUCH"))
