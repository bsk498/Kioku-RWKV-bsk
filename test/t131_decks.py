"""-131: the phone is turned while a held deck's menu is up or a row is slid aside (deckmenu.js): both were placed for the screen as
it was, so they go; the list is as it was, and a height that changes alone (a call's bar) closes nothing.
Needs KIOKU_APP and KIOKU_REAL (ui39, screens84); Playwright.
"""
import asyncio
import os
import sys

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import screens84  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


scr = screens84.Screens(night=False)
from kioku.custom.decks import deckmenu  # noqa: E402

UP, SIDE, CALL = ({"width": w, "height": h} for w, h in ((462, 1002), (1002, 462), (462, 980)))
SEEN = """() => { const on = s => !!document.querySelector(s), r = document.querySelectorAll('tr.deck')[1].getBoundingClientRect();
  return {menu: on('#kd-menu'), lift: on('#kd-lift'), over: on('#kd-over'), slid: on('#kd-swipe'), left: Math.round(r.left), wide: Math.round(r.width)}; }"""
ROW = "(() => { const b = document.querySelectorAll('tr.deck')[1].getBoundingClientRect(); return b.top + b.height / 2; })()"
GONE = {"menu": False, "lift": False, "over": False, "slid": False}


async def main():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx = await browser.new_context(viewport=UP, has_touch=True, device_scale_factor=1)
        pg = await ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        await pg.set_content("<script>window.pycmd = function () {}</script>" + scr.decks())
        await pg.evaluate("js => { (0, eval)(js); }", deckmenu.load_js())
        cdp = await ctx.new_cdp_session(pg)

        async def turn(size):
            await pg.set_viewport_size(size)
            await pg.wait_for_timeout(350)
            return await pg.evaluate(SEEN)

        async def touch(kind, x=0.0, y=0.0):
            await cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [] if kind == "touchEnd" else [{"x": x, "y": y}]})

        plain = await turn(UP)
        side = await turn(SIDE)
        await turn(UP)
        did = await pg.evaluate("document.querySelectorAll('tr.deck')[1].id")
        rows = [{"text": t, "group": "", "icon": i, "danger": i == "delete"} for t, i in (("Rename", "rename"), ("Options", "options"), ("Delete", "delete"))]
        await pg.evaluate("d => kcDeck(d)", {"did": did, "name": "Deck", "why": "", "rows": rows, "how": "menu", "counts": "5 due", "cover": ""})
        await pg.wait_for_timeout(350)
        seen = await pg.evaluate(SEEN)
        check("(a held deck's menu is up)", seen["menu"] and seen["lift"], seen)
        check("another height alone closes nothing", (await turn(CALL))["menu"])
        seen = await turn(SIDE)
        check("turned: the menu and its deck go, the list is as it is on that side", {**seen} == {**side, **GONE}, seen, side)
        seen = await turn(UP)
        check("... and back", seen == {**plain, **GONE}, seen, plain)
        y = await pg.evaluate(ROW)
        await touch("touchStart", 400, y)
        for k in range(1, 12):
            await touch("touchMove", 400 - 20 * k, y)
            await pg.wait_for_timeout(10)
        await touch("touchEnd")
        await pg.wait_for_timeout(400)
        seen = await pg.evaluate(SEEN)
        check("(a row is slid aside)", seen["slid"], seen)
        seen = await turn(SIDE)
        check("turned: it is back in its place", seen == {**side, **GONE}, seen, side)
        check("no error in the page", not errors, errors)
        await browser.close()


asyncio.run(main())
print("all passed" if not failed else f"{len(failed)} FAILED: {failed}")
sys.stdout.flush()
os._exit(1 if failed else 0)
