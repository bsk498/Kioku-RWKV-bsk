"""-56: the kit on Kioku build 19 (Anki fork build 126). The RWKV saved-state fix
lands where the fork now defines the key (aqt.rwkv.cache_metadata) and is seen by
the fork's own callers; the test-model switch notices the fork dropped it; the
top bar's new RWKV link keeps its status dot beside the word. Needs KIOKU_APP
(build 19 or later) and KIOKU_REAL made from it (make_real.sh).

    python3 t56.py
"""
import asyncio
import hashlib
import os
import sys
import tempfile
import types

import paths

paths.fakes(real_aqt=True)
import anki.lang  # noqa: E402

anki.lang.set_lang("en_US")
import aqt  # noqa: E402
from aqt.qt import QApplication  # noqa: E402

app = QApplication.instance() or QApplication(["t56"])
from kioku import custom  # noqa: E402
import kioku.custom.core.start  # noqa: E402
from kioku.custom.core import compat  # noqa: E402
from kioku.custom.bars import topbar  # noqa: E402
from kioku.custom.rwkv import rwkvstate  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    if not ok:
        FAILS.append(name)
        print("FAIL", name, detail)


class Db:
    def execute(self, *a):
        pass

    def commit(self):
        pass


pm = types.SimpleNamespace(meta={custom.config.KEY: {}}, db=Db(), _pickle=lambda m: b"")
aqt.mw = types.SimpleNamespace(pm=pm, app=app, state="deckBrowser")
custom.core.start._backend_ready = True
custom.config._cache = None

import aqt.rwkv_scheduler as rs  # noqa: E402

try:
    import aqt.rwkv.cache_metadata as cm
except ImportError:
    sys.exit("t56: needs Kioku build 19 or later (no aqt.rwkv.cache_metadata here)")

# ---- the saved-state key in its new place -----------------------------------------------------------
check("the key's home is aqt.rwkv.cache_metadata", rwkvstate._home() is cm)
fork_key = cm._rwkv_collection_cache_key
check("rwkv_scheduler only re-exports it", rs._rwkv_collection_cache_key is fork_key)
docs_a = tempfile.mkdtemp(prefix="ContainerA-")
docs_b = tempfile.mkdtemp(prefix="ContainerB-")
import kioku_platform as plat  # noqa: E402

where = {"docs": docs_a}
plat.documents_dir = lambda: where["docs"]


def reviewer(docs, crt=1700000000):
    col = types.SimpleNamespace(path=os.path.join(docs, "Anki2", "User 1", "collection.anki2"),
                                db=types.SimpleNamespace(scalar=lambda sql: crt))
    return types.SimpleNamespace(mw=types.SimpleNamespace(col=col), col=col)


r_a = reviewer(docs_a)
saved_by_a = fork_key(r_a)  # what an earlier install wrote
rwkvstate._patch()
check("patched where it's defined", getattr(cm._rwkv_collection_cache_key, "_kc_wrapped", False))
check("... and the re-export", rs._rwkv_collection_cache_key is cm._rwkv_collection_cache_key)
check("... the check too", cm._rwkv_state_cache_metadata_compatible is rs._rwkv_state_cache_metadata_compatible
      and cm._rwkv_state_cache_metadata_compatible.__qualname__.endswith("metadata_compatible"))
where["docs"] = docs_b
r_b = reviewer(docs_b)
key_b = cm._rwkv_collection_cache_key(r_b)
check("this install's key is folder-free", key_b["path"] == hashlib.sha256(b"Documents/Anki2/User 1/collection.anki2")
      .hexdigest() and key_b["created"] == 1700000000, key_b)
check("the fork's own key differs between folders", fork_key(r_a) != fork_key(r_b))

# the fork's own check, called the way its modules call it (cache_metadata.<name>), sees the moved state
seen = []


def stand_in(reviewer, metadata, **kw):  # the fork's comparison of the collection part only
    seen.append(metadata.get("collection"))
    return metadata.get("collection") == cm._rwkv_collection_cache_key(reviewer)


wrapper = cm._rwkv_state_cache_metadata_compatible
# rebuild the wrapper around the stand-in, as _patch does around the fork's
cm._rwkv_collection_cache_key = fork_key
cm._rwkv_state_cache_metadata_compatible = stand_in
rs._rwkv_collection_cache_key = fork_key
rs._rwkv_state_cache_metadata_compatible = stand_in
rwkvstate._patch()
ok = cm._rwkv_state_cache_metadata_compatible(r_b, {"collection": saved_by_a, "model": {}})
check("an earlier install's state is used through cache_metadata", ok is True, seen)
check("... given this install's key", seen and seen[-1] == cm._rwkv_collection_cache_key(r_b))
ok = cm._rwkv_state_cache_metadata_compatible(r_b, {"collection": {"created": 1600000000, "path": "x"}})
check("another collection's state is not", ok is False)
check("... and noted as not used", rwkvstate._told[-1].startswith("not usable"), rwkvstate._told)
import aqt.rwkv.warmup as warmup  # noqa: E402

check("the fork's callers go through the module (warmup, cache_read, state_cache)",
      "cache_metadata._rwkv_state_cache_metadata_compatible(" in open(warmup.__file__).read())
check("compat: saved-state names found", not [p for p in compat.check() if "saved state" in p], compat.check())

# ---- test models -----------------------------------------------------------------------------------
import aqt.rwkv_model as rm  # noqa: E402

check("the fork has no switch to its test models (the kit's went in -92)",
      "ANKI_RWKV_NEXT_FAMILY" not in open(rm.__file__).read())
# (which ones they are is the fork's: build 128 has new Instant ones. Another one than before: the state is built again)
models = [getattr(rm, f"RWKV_{size}_{kind}_MODEL", None) for size in ("SMALL", "TINY") for kind in ("TWO_HEAD", "INSTANT")]
print("the release models:", models)
check("the release models have the names the kit looks for", all(isinstance(m, str) and m for m in models), models)
patch_src = open(os.path.join(paths.HERE, "..", "tools", "ipa", "points.py"), encoding="utf-8").read()
check("patch_ipa no longer holds a build back for it",
      'os.environ.get("ANKI_RWKV_NEXT_FAMILY") == "1"\', "RWKV test models"' not in patch_src)


# ---- the top bar's RWKV link ------------------------------------------------------------------------
async def top_bar():
    from playwright.async_api import async_playwright

    css = open(os.path.join(paths.APP, "app_packages", "_aqt", "data", "web", "css", "toolbar.css")).read()
    links = "".join(f'<a class="hitem" id="{i}" href=#>{t}</a>' for i, t in
                    (("decks", "Decks"), ("add", "Add"), ("browse", "Browse"), ("stats", "Stats"), ("sync", "Sync"),
                     ("rwkv", "RWKV")))
    html = (f"<html><head><style>{css}</style><style>{topbar.css()}</style></head><body>"
            f"<div class=header><div class=left-tray></div><div class=toolbar>{links}</div>"
            "<div class=right-tray></div></div></body></html>")
    async with async_playwright() as p:
        browser = await paths.launch(p)
        page = await (await browser.new_context(viewport={"width": 462, "height": 60})).new_page()
        await page.set_content(html)
        await page.evaluate("() => { document.getElementById('rwkv').dataset.state = 'ready'; }")
        got = await page.evaluate("""() => {
          const a = document.getElementById('rwkv').getBoundingClientRect();
          const s = getComputedStyle(document.getElementById('rwkv'), '::after');
          const t = document.querySelector('.toolbar');
          return {position: s.position, colour: s.backgroundColor, width: parseFloat(s.width),
                  fits: t.scrollWidth <= t.clientWidth + 1, right: a.right};
        }""")
        await browser.close()
    return got


got = asyncio.run(top_bar())
check("RWKV's status dot beside the word", got["position"] == "static" and got["colour"] == "rgb(50, 196, 117)"
      and got["width"] < 12, got)
check("six links fit at 462 px", got["fits"] and got["right"] <= 462, got)

from kioku.custom.settings import whatsnew  # noqa: E402

# (-57: Change Notes keeps every build, newest first; the version moves on)
check("Change Notes: -56 listed", any(b.startswith("-56") for b, _ in whatsnew.WHATS_NEW))
check("version: -56 or later", int(custom.VERSION.rsplit("-", 1)[1]) >= 56)
print(f"{N[0] - len(FAILS)} of {N[0]} checks passed")
sys.exit(1 if FAILS else 0)
