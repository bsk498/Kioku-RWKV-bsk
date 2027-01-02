# Building and updating

How the IPA is made, how a new Kioku RWKV build gets into it, and what is changed in the app. Kioku RWKV here is
[mcgrizzz's](https://github.com/mcgrizzz/kioku-rwkv), which this app is made from. The [README](../README.md) has
the install, and [ARCHITECTURE.md](ARCHITECTURE.md) how the code is built.

## On a computer

```sh
python3 tools/kioku_update.py local                   # newest Kioku RWKV + these changes
python3 tools/kioku_update.py local --ipa Kioku.ipa   # or a Kioku IPA you have
```

This writes `out/Kioku-RWKV-custom-<build>.ipa`, unsigned. Open it in BariStore, SideStore, AltStore or Sideloadly.

It needs Python 3.9 or later and no packages. Python 3.13, this one or `python3.13` on the PATH (`brew install python@3.13`),
also compiles the app's Python to bytecode. Without it the app works, but its first starts are slower.

The last lines say whether every patch point was found, the places in Kioku and Anki that these changes hold on to. If an update moved
one, only the feature that needs it switches off, and the app says which at the top of Settings. ARCHITECTURE.md says how to follow it.

`patch_ipa.py` is the step in the middle, by itself:

```sh
python3 patch_ipa.py Kioku.ipa                                # writes Kioku-custom.ipa
python3 patch_ipa.py Kioku.ipa --from Kioku-RWKV-custom.ipa   # the same, with the changes copied from an IPA that has them
```

## On GitHub

`.github/workflows/build.yml` runs every six hours, when the app's files change on `main`, and by hand from the Actions tab.
If Kioku RWKV has a new build, or something here changed, it

1. downloads that build and checks it against the sha256 that Kioku RWKV publishes;
2. puts the changes in and gives the app a version of its own, so that the stores see an update. In 128.145.22 the 128 is the build
   of JSchoreels/anki (J128), 145 the version of the changes in `custom/`, and 22 the run that made it. The release is called
   Kioku 26.11 (24.145.J128): Kioku RWKV's version and build, the version of the changes, and JSchoreels/anki's build;
3. runs all of the [tests](../test/README.md) against the new build's own Anki code;
4. publishes a release, and the source that BariStore, SideStore, AltStore and LiveContainer read:
   `https://github.com/<owner>/<repository>/releases/download/source/apps.json`.

A private repository skips all of this, since the stores can't read its releases.

If a patch point moved or a test holds it back, the build stays a pre-release, an issue lists what is wrong, and the source keeps
offering the build before. To publish it all the same, use Run workflow with "Publish even if patch points moved or tests failed"
ticked. The page of each run says how many tests passed and what came of it. The last three builds that were offered stay among the
releases.

The stores go by that version, so a change to the app is published once `VERSION` in `custom/__init__.py` is raised, with an entry at the
top of `CHANGELOG.md`, which becomes the release's notes.

**Which failures hold a build back.** Many tests measure time or sizes, so one may fail only because of GitHub's machine. Each is
tried twice, and those that still fail are run with the build that the stores offer now as well:

| The test | The new build |
| --- | --- |
| is one of the seven essential ones (`ESSENTIAL` in `tools/kioku_update.py`) | is held back |
| passes with the build before | is held back |
| fails with the build before too, and only Kioku RWKV changed | is offered |
| fails with the build before too, and something here changed | is held back, unless that test had failed when the build before was published |
| can't be tried with the build before | is held back |

`state.json`, beside `apps.json` in the release "source", keeps the names of the tests that failed when a build was published. So a
test that fails for the first time after a change here stops the build once, and publishing it anyway makes it a known one. This goes
by a test's name: something new that breaks in a test known to fail isn't noticed.

**To try it first,** use Run workflow with "Only build and test, publish nothing" ticked. It builds in any case, on any branch, also in
a private repository, and touches neither releases nor issues. What the tests said is under Artifacts on the run's page for a week,
as it is for a build that was held back.

**Your own copy.** Fork the repository and turn on Issues in its Settings. On the Actions tab allow workflows, open Build Kioku,
enable it if GitHub asks, and start it once with Run workflow. Your source is at the address above with your name in it. The first
build has none before it to compare with, so any test that fails on GitHub's machine holds it back: read the issue, and publish it
anyway if that is all. For an install page of your own, set Settings › Pages to the branch `main` and the folder `/docs`; it finds
your repository by its own address. GitHub pauses scheduled workflows after 60 days without a commit; the Actions tab turns them on
again.

To follow another Kioku build, put the address of its source into `tools/upstream.json` and take `built_here` out there: the two
count their builds apart.

## Kioku RWKV, built here

A new release of JSchoreels/anki can reach this app in two ways. Its engine is compiled for iOS into the app itself, so the newer
Anki can't be put into an IPA that exists already: one of the two has to build Kioku RWKV with it.

- **Through mcgrizzz:** Kioku RWKV builds each release by itself, and Build Kioku looks for that every six hours. Nothing to do.
- **From JSchoreels/anki, here:** when mcgrizzz's build failed or you don't want to wait for it. On the Actions tab open Build
  Kioku RWKV (`.github/workflows/base.yml`) and press Run workflow. It takes the newest release, or the one you name.

It runs Kioku RWKV's own build scripts, at the newest commit of its `main` unless you name another, and puts the IPA and a source for
it into the release "base". Then it starts Build Kioku, which tests it with the changes here and offers it like any other build.

A release for a new version of Anki (26.12 after 26.11) needs other versions of Python, Qt and the packages too. Kioku RWKV makes a
branch with those, `rwkv-watch/` and the release's name, and the workflow builds that. Until the branch is there it stops and says so.

Of mcgrizzz's build and the one made here, Build Kioku takes the one with the newer Anki. With the same Anki the higher build number
counts. The build here gets the number of Kioku RWKV's own run of that commit, or of its newest run if that commit had none, so the
next one from there counts higher.

It needs one of GitHub's Macs (Kioku RWKV allows four hours for it), which is free in a public repository only; a private one skips
it. In a copy of your own, put your address into `built_here` in `tools/upstream.json`.

## What is changed in the app

- The folder `app/kioku/custom/` is added, with the Remaining Time add-on in it.
- `app/kioku/__main__.py` gets two guarded calls: `before_anki()` right after `_setup_environment()`, and `apply()` right after
  `patches.apply()`. If one of them fails, Kioku starts as it comes.
- Info.plist gets the version, the other app icons, the files Kioku can open and 120 Hz.
- The launch screen is made black.
- A compiled protobuf is added, and the app's Python is compiled to bytecode (below).

Apart from these three (`__main__.py`, Info.plist and the launch screen) no file of Kioku's is edited, and none of Anki's or the RWKV
fork's. Everything else is patched while the app runs, and checked first.

## Turning it off

- In the app, ☰ › Settings… › General › All Changes. Off, the switch is at the top of Tools › Preferences › Phone. Redesigned Parts has
  a switch for each part. Remaining Time is an add-on and stays until it is switched off in Tools › Add-ons.
- Kioku's Start in Safe Mode (touch and hold the app icon) starts once without these changes and without add-ons.
- A crash in Qt, WebKit or RWKV's engine can't be caught in Python. So if a new build doesn't finish starting twice in a row before
  it has ever started fine, the third start runs without the changes and asks whether to turn them on again
  (`custom/core/safestart.py`). A newer build tries again by itself.
- The IPA of Kioku or Kioku RWKV goes over this one and keeps the collection.

## Compiled protobuf

Every call between Anki and its Rust engine packs and unpacks protobuf messages, RWKV's scheduling included. PyPI has no compiled
protobuf for iOS, so Kioku uses the one in plain Python. `native/google._upb._message` is protobuf 7.36.2's own C module, built for
the phone. Measured with Anki's messages, in µs, plain and compiled:

| | Python | compiled |
| --- | --- | --- |
| scheduling states of a card | 89 | 0.6 |
| a review queue of 50 cards | 1,777 | 6.6 |
| a tree of some 370 decks | 2,542 | 17 |

984 random messages over Anki's 25 .proto files read the same both ways. It goes in only where the app has protobuf 7.36.2 on Python
3.13. If several starts in a row don't get as far as Anki's window with it, the next one goes back to the plain one
(`custom/core/fastpb.py`).

To build it again, for another protobuf or Python: compile protobuf's `python/` and `upb/` C sources with clang
`--target=arm64-apple-ios13.0` against iOS headers and the app's Python headers, link with
`-install_name @rpath/google._upb._message.framework/google._upb._message` against libSystem and the app's `Python.framework`, and
change `PB_VERSION` in `tools/ipa/hooks.py`.

## Bytecode

`patch_ipa.py` compiles every .py in the app into unchecked .pyc files. The app's folder is read-only on the phone, so without them
Python compiles each module it imports at every cold start. It takes the app's own Python version (3.13) and adds about 16 MB.

Of the modules that a start imports, some 980, the same .pyc files are written into one file as well, `custom/code.pack`, so
that they don't have to be looked for and opened one by one (`custom/core/onefile.py`). Which ones is read from the sources
(`tools/ipa/bytecode.py`). It adds 17 MB to the app and 6.6 MB to the IPA. The app uses it only with the BUILD.json of the same
build. Without it, each module loads from its own file.

## App icons

`appicons/` has Anki's logo, from [Anki's repository](https://github.com/ankitects/anki) (`qt/installer/app/resources/anki.icns`),
as a full square, and a dark and a tinted one each of Anki's and Kioku's, which `tools/make_icons.py` draws. Settings › Appearance ›
App Icon switches between them.
