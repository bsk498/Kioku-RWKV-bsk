"""custom.apply() as the app runs it (before Anki's backend), then the
backend step, with the fork's real aqt. Kioku's own modules are thin
stand-ins here, so modules that need Kioku's real classes may report that;
the modules changed in -32 must install cleanly."""
import os, sys, types, logging, io

import paths

paths.fakes(real_aqt=True)
buf = io.StringIO()
logging.basicConfig(level=logging.INFO, stream=buf, format="%(levelname)s %(name)s: %(message)s")

import aqt
from kioku import custom
import kioku.custom.core.start  # noqa: E402
from kioku.custom.core import compat

custom.apply()                      # no backend yet, no main window: as on the phone
before = list(compat.problems)
import anki.lang
anki.lang.set_lang("en_US")
custom.core.start._backend_up()                # what the kit's wrapper around setupLangAndBackend runs
changed = ("recover", "pace", "speed", "touch", "compatibility")
mine = [p for p in compat.problems if p.split(":")[0].split(" (")[0] in ("recover", "pace", "speed", "touch")]
print("problems naming the changed modules:", mine or "none")
others = sorted({p.split(":")[0] for p in compat.problems} - set(changed))
print("others (stand-in Kioku here):", ", ".join(others) or "none")
assert not mine
from aqt.reviewer import Reviewer
import aqt.addons
def by(fn):
    """What the kit has put around it, the outermost first."""
    found = []
    while fn is not None:
        found.append(getattr(fn, "_kc_by", ""))
        fn = getattr(fn, "__wrapped__", None)
    return "\n".join(found)


assert by(Reviewer._getTypedAnswer).count(".pace.") == by(Reviewer._getTypedAnswer).count(".pagescripts.") == 1
loading = by(aqt.addons.AddonManager.loadAddons)
assert loading.count(".speed.") == loading.count(".heataddon.") == 1, loading
log = buf.getvalue()
assert f"kioku.custom {custom.VERSION}" in log
for line in log.splitlines():
    if any(k in line for k in ("recover", "pace", "bytecode", "status bar")):
        print("  log:", line[:150])
print("OK")
