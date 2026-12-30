"""The compiled-protobuf guard: one start that doesn't finish (an update being installed, the app left at once) doesn't
switch it off; an OFF from another build is tried again. Each case is one or more 'starts' against a Documents folder."""
import logging, os, sys, tempfile

import paths

paths.fakes()
from kioku import custom
from kioku.custom.core import fastpb

logging.disable(logging.CRITICAL)
fastpb.implementation = lambda: "upb"            # the real one imports protobuf, which only a real start may do

def start(docs, finish):
    """One launch: choose at the very start; settled() if it gets as far as Anki's window."""
    sys.modules.pop("google.protobuf", None)
    sys.meta_path[:] = [m for m in sys.meta_path if not isinstance(m, fastpb._Hide)]
    os.environ.pop("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", None)
    fastpb._state, fastpb._settled = "not chosen", False
    fastpb.choose(docs)
    on = os.environ.get("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION") == "upb"
    assert on == fastpb._state.startswith("on"), fastpb._state
    assert on != any(isinstance(m, fastpb._Hide) for m in sys.meta_path)
    if finish:
        fastpb.settled(); fastpb.settled()
    return on

def docs(**files):
    d = tempfile.mkdtemp()
    for name, text in files.items():
        open(os.path.join(d, getattr(fastpb, name)), "w").write(text)
    return d
has = lambda d, name: os.path.exists(os.path.join(d, getattr(fastpb, name)))
text = lambda d, name: open(os.path.join(d, getattr(fastpb, name))).read()

# a first start that finishes: on, proved
d = docs()
assert start(d, True) and not has(d, "TRYING") and text(d, "PROVED") == fastpb._key()
# proved: starts that don't finish are counted and it stays on (five in a row here), then one finishes
for n in range(1, 6):
    assert start(d, False) and text(d, "TRYING") == str(n)
assert start(d, True) and not has(d, "TRYING") and not has(d, "OFF")
# proved: only the sixth unfinished start in a row switches it off
for n in range(6):
    assert start(d, False)
assert not start(d, True) and fastpb.GUARD_NOTE in text(d, "OFF") and custom.VERSION in text(d, "OFF")
assert not start(d, True)                         # this build's own guard: stays off
# never proved: two in a row, then off at the third
d = docs()
assert start(d, False) and start(d, False) and not start(d, True) and has(d, "OFF")
# The phone on 2026-12-09: -33's guard wrote OFF after one unfinished start
d = docs(OFF="the last start with compiled protobuf didn't finish\n")
assert start(d, True) and "switched back on" in fastpb._state and not has(d, "OFF") and has(d, "PROVED")
assert start(d, True) and fastpb._state == "on"
# an OFF that names no build (the Diagnostics switch's, up to -56): another build's, removed
d = docs(OFF="switched off in Diagnostics\n", PROVED=fastpb._key())
assert start(d, True) and not has(d, "OFF") and start(d, True)
# a new iOS or Python: proof from the old one doesn't count
d = docs(PROVED="3.13|some other iOS", TRYING="2")
assert not start(d, True)
print("t34_fastpb: ok")
