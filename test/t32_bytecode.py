"""speed 10: with bytecode writing off at launch (python -B here), add-ons
keep their bytecode once the kit has run; left alone when Responsive UI is
off or when the launcher already writes bytecode. Then: what a start saves."""
import os, shutil, subprocess, sys, tempfile, textwrap, time

import paths

paths.fakes()
ENV = paths.ENV
tmp = tempfile.mkdtemp(prefix="kc-bc-")
addons = os.path.join(tmp, "addons21")

CHILD = textwrap.dedent('''
    import sys, types, json
    sys.path.insert(0, %(env)r)
    import aqt
    from kioku import custom
    from kioku.custom.system import speed
    aqt.mw = types.SimpleNamespace(pm=types.SimpleNamespace(meta={custom.config.KEY: %(settings)r}), state="startup")
    # Anki's AddonManager, as far as loading goes
    mod = types.ModuleType("aqt.addons")
    class AddonManager:
        def loadAddons(self):
            sys.path.insert(0, %(addons)r)
            __import__("my_addon")
    mod.AddonManager = AddonManager
    sys.modules["aqt.addons"] = mod
    aqt.addons = mod
    before = sys.dont_write_bytecode
    speed._patch_addons()
    speed._patch_addons()
    AddonManager().loadAddons()
    import my_addon.late  # an add-on importing more of itself later in the session
    print(json.dumps({"before": before, "after": sys.dont_write_bytecode}))
    speed.apply() if %(reapply)r else None
    print(json.dumps({"final": sys.dont_write_bytecode}))
''')


def fresh():
    shutil.rmtree(addons, ignore_errors=True)
    os.makedirs(os.path.join(addons, "my_addon"))
    for name in ("__init__", "late"):
        with open(os.path.join(addons, "my_addon", name + ".py"), "w") as f:
            f.write("VALUE = 1\n")


def run(flags, settings, reapply=False):
    fresh()
    code = CHILD % dict(env=ENV, settings=settings, addons=addons, reapply=reapply)
    out = subprocess.run([sys.executable, *flags, "-c", code], capture_output=True, text=True,
                         env={**os.environ, "PYTHONDONTWRITEBYTECODE": ""})
    assert out.returncode == 0, out.stderr[-2000:]
    cache = os.path.join(addons, "my_addon", "__pycache__")
    kept = sorted(os.listdir(cache)) if os.path.isdir(cache) else []
    return out.stdout.strip().splitlines(), [k.split(".")[0] for k in kept]


import json

lines, kept = run(["-B"], {})
a = json.loads(lines[0])
assert a == {"before": True, "after": False}, a
assert kept == ["__init__", "late"], kept
print("launcher with bytecode off, Responsive UI on :", kept)

lines, kept = run(["-B"], {"speed": False})
a = json.loads(lines[0])
assert a["after"] is True and kept == [], (a, kept)
print("launcher with bytecode off, Responsive UI off:", kept)

lines, kept = run([], {})
a = json.loads(lines[0])
assert a == {"before": False, "after": False}, a
assert kept == ["__init__", "late"]
print("launcher already writing bytecode            :", kept)

# switching Responsive UI off later puts the launcher's choice back; on again, ours
lines, kept = run(["-B"], {}, reapply=True)
assert json.loads(lines[1]) == {"final": False}
print("re-applied with the switch on: still kept")

# --- what it saves: compile from source against reading the kept bytecode ---------
import glob, importlib.util, marshal, py_compile

lib = os.path.dirname(os.__file__)
files = []
for pattern in ("asyncio/*.py", "email/*.py", "json/*.py", "xml/etree/*.py", "http/*.py",
                "urllib/*.py", "concurrent/futures/*.py", "logging/*.py", "unittest/*.py",
                "argparse.py", "typing.py", "dataclasses.py", "inspect.py", "ast.py"):
    files += glob.glob(os.path.join(lib, pattern))
size = sum(os.path.getsize(f) for f in files)
work = os.path.join(tmp, "src")
os.makedirs(work)
pycs = []
for i, f in enumerate(files):
    dst = os.path.join(work, f"m{i}.py")
    shutil.copy(f, dst)
    pycs.append(py_compile.compile(dst, cfile=dst + "c", doraise=True))

def from_source():
    for i in range(len(files)):
        p = os.path.join(work, f"m{i}.py")
        with open(p, "rb") as fh:
            compile(fh.read(), p, "exec", dont_inherit=True)

def from_cache():
    for p in pycs:
        with open(p, "rb") as fh:
            marshal.loads(fh.read()[16:])

def best(fn, n=5):
    t = []
    for _ in range(n):
        s = time.perf_counter(); fn(); t.append(time.perf_counter() - s)
    return min(t) * 1000

src_ms, pyc_ms = best(from_source), best(from_cache)
print(f"{len(files)} modules, {size / 1e6:.2f} MB of source: compiled {src_ms:.0f} ms, "
      f"from kept bytecode {pyc_ms:.0f} ms ({src_ms / pyc_ms:.0f}x; "
      f"{(src_ms - pyc_ms) / (size / 1e6):.0f} ms saved per MB of add-on source, on this server)")
shutil.rmtree(tmp, ignore_errors=True)
print("OK")
