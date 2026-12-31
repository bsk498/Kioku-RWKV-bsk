# How the kit is built

Kioku runs desktop Anki (Qt, in Python) on an iPhone, with the RWKV fork of Anki inside. The kit in `custom/` turns that
into an app that looks and behaves like one made for the phone. It is a Python package beside
Anki's, Kioku's and the fork's own files that adds hooks and wraps functions while the app starts, and edits none of theirs but
the two calls that start it (BUILDING.md lists what else the build script changes).

Three promises shape everything below:

1. **Anki still works when the kit doesn't.** A place that an update moved switches one feature off, not the app.
2. **RWKV is left alone.** The kit shows what RWKV says. Its scoring, queue order, options and timing are the fork's.
3. **A new Kioku or RWKV build goes in without work** as long as the places the kit leans on are still there, and a list says
   which ones aren't.

## From the IPA to the first card

```
patch_ipa.py            puts custom/ into the app, adds two calls to kioku/__main__.py, checks tools/ipa/points.py
    │
kioku/__main__.py       before_anki(documents) ─→ core/onefile    the code of a start's modules, out of one file
    │                                             core/madeonce   code that Python would make anew at each start, kept
    │                                             core/later      what is imported only once it is used
    │                                             core/fastpb     compiled or plain protobuf, chosen before its first import
    │                   Kioku's own patches
    └                   apply() ─→ core/start.apply
                            core/safestart    two starts that didn't finish: stock Kioku this time, and a question
                            FEATURES          each module's install(), in the order of the list
                            core/compat       what an update moved, for the top of Settings
Anki's backend is up    after_backend(…) ─→ what needs aqt.deckbrowser, aqt.overview and the like
```

`core/start.py` holds the whole order in one tuple, `FEATURES`. Later features wrap what earlier ones put there, so the order
matters in a few places; a comment beside the name says why. Nothing starts by being imported.

## The packages

| Package | What is in it |
| --- | --- |
| `config.py` | Every setting with its default; `on(feature)`, `value(key)`, `save`. Stored in the profile manager's meta, per device. |
| `api.py` | What an add-on may ask of the kit. The only part whose names are a promise. |
| `core` | Starting, the start guard, checks after an update, and the tools below. |
| `system` | The app itself: speed, battery, sync, audio, files, bundled add-ons. |
| `review` | A card on the screen: answer bar, the wait between cards, the card's look. |
| `decks` | The deck list and a deck's page. |
| `bars` | The top bar, its status and colors, and how the screen moves. |
| `input` | Fingers, scrolling, the edge swipe, game controllers. |
| `ui` | The iOS look: lists, title bars, menus, short messages, text size. |
| `windows` | Anki's own windows, alerts and add-ons' settings in that look. |
| `browse` | Browse and the editor. |
| `settings` | Preferences: the rows, and the web page that draws them. |
| `usage` | Live Usage, profiling, the pace of a review. |
| `rwkv` | What Kioku shows of RWKV and of Remaining Time. Never how RWKV works. |
| `web/<package>` | The CSS and JavaScript the pages get, one file per feature. |

`addons/rt_rwkv` is Remaining Time, an ordinary Anki add-on that also runs on a computer. It talks to the kit through
`api.py` and does without where there is none.

## The tools every feature uses

**`core/patch.py`: wrapping a function.** For what has no hook. The function that was there comes in as `plain`.

```python
@around(Reviewer, "nextCard")
def next_card(plain, self):
    plain(self)
    _shown(self)
```

A name that is gone raises at once, so `start.run` leaves the feature out and the top of Settings names it. Installing twice changes
nothing. `patch.points()` lists all that is wrapped.

**`core/pages.py`: Anki's web pages.** `dress(add, "Reviewer")` adds to a page as Anki makes it; `listen("kc-hold", act)`
hears `pycmd("kc-hold:…")` from it. There is one callback in each of Anki's two hooks, however many features there are.
Every message of the kit starts with `kc`, so a grade passes all of them with one comparison.

**`core/assets.py`: styles and scripts.** `style("review/bottombar.css", PAD=14)` and `script("review/swipegrade.js",
CONFIG=…)` read files under `web/` and put values in for `__PAD__` and `__CONFIG__`. A value that is missing or left over is an
error at once.

**`core/objc.py`: one of iOS's own methods.** `override(cls, selector, answers, takes, ours)` puts a function of the kit's before
a method of an Objective-C class, for what iOS asks and no hook tells (the status bar's text, a file handed to Kioku). The
method that was there runs when ours asks for it.

**`core/state.py`** answers what many ask: is it dark, is Kioku in front, is a review on the screen. **`core/guard.py`** keeps an
error in a callback of the kit from reaching Anki's error window: it is logged once, and the callback stays.

## How the modules are cut

- One subject to a module, named after it: `review/undotoast.py` is the Undo capsule and nothing else. The first line of its
  docstring says what the user sees. The rest says why it is done this way, with the numbers it was decided on.
- A name is imported from where it lives. No module passes on another's names.
- What a feature remembers sits in one place in its module (a small dataclass, or `_s`), never in a copy: `from x import y` of
  something that is assigned again later keeps the old value.
- Style and script are files under `web/`, never strings in Python, so an editor and `node --check` can read them.
- Work that isn't needed for the first screen is imported where it is used. The first screen and the time between two cards are
  what every change is measured by.

## Adding a feature

1. Pick the package by what the feature is about and write a module with `install()`. Its docstring says what the user sees and
   why it is done this way.
2. Give it a key in `config.DEFAULTS`, ask `config.on("key")` when it runs rather than when it installs, and give it a row in
   `settings/`. A switch then needs no restart.
3. Add it to `FEATURES`.
4. For every private name of Kioku, Anki or the fork it uses, add a line to `tools/ipa/points.py`, and to `core/compat.py` if
   the phone should check it too. A public hook of Anki's is better than either.
5. Write a test that fails without it (`test/README.md`).

## Taking in a new Kioku or RWKV build

```sh
python3 tools/kioku_update.py local        # fetches the newest build, patches it, lists what moved
```

"Every patch point found." means the kit fits. Otherwise each line names the file, the text that is gone and the feature that
depends on it: find where it went, change the feature and the line in `points.py`. Then make the test folders from the new build
(`test/README.md`, Set up once) and, from `test/`:

```sh
python3 snapshot.py old.json                                                   # (before that, with the build before)
python3 snapshot.py new.json && python3 snapshot.py --diff old.json new.json   # patches, hooks, pages, settings: what differs
python3 run.py                                                                 # all the tests
```

`snapshot.py` is also the check for a rewrite that should change nothing.

## Rules that were paid for

Each of these was a crash or a fault on the phone that nothing on a desktop showed.

- **A signal of something Qt made itself never gets a lambda.** `destroyed` and the signals of a viewport, header or scroll bar
  get a function of a module or a method. Python's garbage collector may clear a function made on the spot while Qt still calls
  it, and that ends the app.
- **An object of Qt's own has to be kept to be heard.** Once the garbage collector has taken Python's wrapper of the screen, nothing
  connected to it is called any more. For a turn of the phone, use `state.watch_screen`.
- **iOS's view of a closed widget says nothing about its size.** Qt only hides the native window. Ask the widget:
  `min(height(), maximumHeight())`.
- **An `NSArray` from rubicon is a Python list.** Use `len()` or a loop. `.count` is `list.count`.
- **`time.monotonic()` stands still while the phone sleeps.** For how long Kioku was away, use `core/clock.py`.
- **The app's folder is read-only.** Bytecode is made when the IPA is built. Anything written goes to Documents or the profile.
- **Qt looks at a slot's own arguments.** A wrapped method that a signal calls has to name the ones it ignores
  (`core/patch.py`).
- **Anki's modules for screens ask for translations as they are imported.** Import them after the backend is up
  (`start.after_backend`).
- **Nothing runs while the app is in the background** beyond the time iOS grants for a sync.

## Where the history is

`CHANGELOG.md` has what changed for the user in each build. Why something is done the way it is stands in the docstring of its
module, and what a build fixed in the docstring of its test.
