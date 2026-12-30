"""Offers to switch the original Remaining Time add-on off: this one replaces it, and both would draw a timer bar.
Declined once, it isn't offered again.
"""

from __future__ import annotations

import os

from .files import user_file, write_text
from .tasks import log

OLD_ADDON = "872689792"
DECLINED_FLAG = user_file("keep_old_addon")


def offer_disable_old(mw) -> None:
    manager = mw.addonManager
    try:
        if os.path.exists(DECLINED_FLAG):
            return
        if OLD_ADDON not in manager.allAddons() or not manager.isEnabled(OLD_ADDON):
            return
    except Exception as e:
        log("looking for the original add-on failed:", e)
        return
    from aqt.utils import askUser, tooltip

    if askUser(
        "The old Remaining Time add-on is still enabled. This add-on replaces it "
        "(both would draw a timer bar).\n\nDisable the old one now? Anki needs a "
        "restart afterwards.",
        title="Remaining Time",
    ):
        manager.toggleEnabled(OLD_ADDON, enable=False)
        tooltip("Old Remaining Time disabled. Restart Anki to finish.", period=5000)
        return
    try:
        write_text(DECLINED_FLAG, "")
    except Exception as e:
        log("could not keep the answer:", e)
