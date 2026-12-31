"""Where the tests find things. Without the variables, in work/ as README.md sets it up.

    KIOKU_APP   the unpacked app (…/Payload/Kioku.app)
    KIOKU_REAL  a folder made by make_real.sh: the fork's anki, aqt and _aqt with a stock Linux engine
    KIOKU_IPA   the IPA to build from (the newest one in work/)
"""
import glob
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.join(HERE, "env")
WORK = os.path.join(os.path.dirname(HERE), "work")
APP = os.environ.get("KIOKU_APP", os.path.join(WORK, "app", "Payload", "Kioku.app"))
REAL = os.environ.get("KIOKU_REAL", os.path.join(WORK, "real"))
IPA = os.environ.get("KIOKU_IPA") or max(
    glob.glob(os.path.join(WORK, "Kioku-upstream-*.ipa")), key=os.path.getmtime, default=os.path.join(WORK, "none.ipa")
)
os.environ.update(KIOKU_APP=APP, KIOKU_REAL=REAL, KIOKU_IPA=IPA)  # (for tests and what they start that ask there)
# no test asks the internet: what a site says that day would change what is tested (the fork asks one at each start)
os.environ.update(HTTPS_PROXY="http://127.0.0.1:9", https_proxy="http://127.0.0.1:9")


def need_app() -> str:
    if not os.path.isdir(os.path.join(APP, "app_packages", "aqt")):
        sys.exit(f"set KIOKU_APP to the unpacked Kioku.app (not found: {APP})")
    return APP


def kit_source(name: str) -> str:
    """The text of one of the kit's modules ("topbar", "topbar.py"), whichever package it is in."""
    name = name if name.endswith(".py") else name + ".py"
    found = glob.glob(os.path.join(os.path.dirname(HERE), "custom", "**", name), recursive=True)
    if name != "__init__.py" and len(found) != 1:
        raise FileNotFoundError(f"{name} in the kit: {found}")
    with open(min(found, key=len), encoding="utf-8") as f:
        return f.read()


def settings_source() -> str:
    """The texts of all of the kit's Settings (custom/settings)."""
    import glob

    found = glob.glob(os.path.join(os.path.dirname(HERE), "custom", "settings", "**", "*.py"), recursive=True)
    return "\n".join(open(p, encoding="utf-8").read() for p in sorted(found))


def fakes(real_aqt: bool = False) -> None:
    """Stand-ins for Kioku (and for Anki unless real_aqt) on sys.path, with
    the pieces copied from the app that are plain Python."""
    app = need_app()
    # (each is put in place whole: another test may be reading it at this moment)
    reviewer, webscripts = os.path.join(ENV, "aqt", "reviewer.py"), os.path.join(ENV, "kioku", "webscripts.py")
    mine = f".{os.getpid()}"
    subprocess.run([sys.executable, os.path.join(HERE, "build_fake_reviewer.py"),
                    os.path.join(app, "app_packages", "aqt", "reviewer.py"), reviewer + mine],
                   check=True, stdout=subprocess.DEVNULL)
    shutil.copy(os.path.join(app, "app", "kioku", "webscripts.py"), webscripts + mine)
    os.replace(reviewer + mine, reviewer)
    os.replace(webscripts + mine, webscripts)
    if real_aqt:
        site = os.path.join(REAL, "site")
        if not os.path.isdir(os.path.join(site, "aqt")):
            sys.exit(f"run make_real.sh first (not found: {site})")
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        os.environ.setdefault("XDG_DATA_HOME", os.path.join(REAL, "data"))
        sys.path[:0] = [site, ENV]
    else:
        sys.path.insert(0, ENV)


async def launch(p):
    """WebKit (the phone's engine) when Playwright has it, else Chromium:
    a container may ship only Chromium. Layout checks hold for both."""
    try:
        return await p.webkit.launch()
    except Exception as e:
        print(f"(WebKit not available, using Chromium: {type(e).__name__})")
    try:
        return await p.chromium.launch()
    except Exception:
        # a pre-installed browser of another Playwright version
        found = sorted(glob.glob("/opt/pw-browsers/chromium*/chrome-linux64/chrome")) or ["/opt/pw-browsers/chromium"]
        return await p.chromium.launch(executable_path=found[-1])
