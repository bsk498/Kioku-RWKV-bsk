# Tests

They run on a computer, offscreen, against the phone app's own Anki: the RWKV fork's `anki` and `aqt` come out of the IPA and
get a stock Linux engine. What only iOS has (UIKit, Core Animation, Kioku's Objective-C) is a stand-in.

## Set up once

On Linux, with Python 3.13, node and gcc:

```sh
python3 tools/kioku_update.py local                      # leaves the newest Kioku RWKV in work/ (and a build in out/)
unzip -q work/Kioku-upstream-*.ipa -d work/app
sh test/make_real.sh work/app/Payload/Kioku.app          # work/real: the fork's aqt with a stock engine (and requirements.txt)
playwright install chromium
```

The tests look there; `KIOKU_APP`, `KIOKU_REAL` and `KIOKU_IPA` name other places.

On a bare Linux container Qt also wants `libegl1 libgl1 libxkbcommon0 libnss3 libasound2t64 fonts-dejavu-core`, and
`playwright install --with-deps chromium` brings the browser's libraries. Tests that measure texts count on `fonts-inter` with
`env/fonts.conf` as `~/.config/fontconfig/fonts.conf`. If `make_real.sh` stops at "Cannot uninstall blinker",
`pip install --ignore-installed blinker` first. Tests that open a page use Playwright: its WebKit where there is one, its Chromium
otherwise. `t70_tooling.py` builds a real IPA.

## Run

```sh
python3 test/run.py                 # all, several at a time, the slowest first
python3 test/run.py t94 t127_core   # some
cd test && python3 t94.py           # one by itself, with all it says
```

Each test is a script that prints `ok` or `FAIL` for every check and ends with 1 if one failed. A test that fails among others is
run again by itself before it counts, because some measure time, and one that hangs is stopped (`--limit`). `t57_watcher.py` and
`t57_remeasure.py` need a checkout of Kioku's own source and are left out.

Run them at one pixel a point (no `UI39_DPR`), and without `UI39_SCREEN` except where a test's docstring says otherwise.

GitHub runs all of them on every new build, and again those that fail on the build before (docs/BUILDING.md, "Which failures hold a
build back"). So a test must not count on one computer: no paths outside this folder but temporary ones, and nothing it needs that
isn't in `requirements.txt` or the workflow.

## What there is

- `tNNN*.py`: what build -NNN fixed or added, each check failing on the build before. The docstring says what it covers.
- `snapshot.py`: everything the kit does to Anki, written to a file: functions wrapped, hooks, what each page gets with every
  switch both ways, the rows of Settings. `--diff` compares two. For a rewrite that should change nothing, and for a new Kioku.
- `ui39.py`: a phone-sized app with the kit in it: the fork's real `aqt`, a real profile and collection. Most tests start from
  it. `UI39_SCREEN=WxH` and `UI39_SAFE=top,bottom` make it another device.
- `ui43.py`, `browse84.py`, `pages45.py`, `web94.py`: the same for Anki's windows, Browse, the review and deck pages in a
  browser, and Settings as a web page. `undo130.py`: that page beside a real collection, for Undo.
- `board135.py`: Remaining Time's dashboard, its window and page beside a collection with some months of answers.
- `main135.py`: Anki's own main window with Anki's own engine, for what closes the profile and opens it again.
- `sync138.py`: Anki's own sync server on this computer, behind a relay that is slow, silent or hangs up when told to.
- `pictures.py`: the pictures of the README and the install page, in `docs/images`.
- `screens84.py OUT`, `audit39.py OUT`, `ui43.py OUT light`: pictures of every screen. `audit44.py` and `t85_overlap.py` look for
  parts that overlap or are cut off.
- `old84.py`: switches the redesign of -84 off, for tests of what was there before.
- `env/`: the stand-ins for Kioku's own modules. `fakeobjc.c`: a small Objective-C runtime. `paths.py`: where things are.

## Not covered

What iOS itself does: its gestures at the screen's edges, ending a page's process, the time it gives an app in the
background, how warm the phone gets. `kioku.log` (Settings › General › Diagnostics) says how those went.
