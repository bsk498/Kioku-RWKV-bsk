"""-115: Sync's symbol in the tab bar turns about its own middle, small (scrolled down) as well as large, upright and sideways.

The capsule's own rules (web/bars/tabbar.css) on the five links, in Chromium. Needs Playwright only
(KC_CHROMIUM: another Chromium than its own).
"""
import ast
import asyncio
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(os.path.dirname(HERE), "custom")
with open(os.path.join(KIT, "bars", "tabbar.py"), encoding="utf-8") as f:
    given = {n.targets[0].id: n.value for n in reversed(ast.parse(f.read()).body)
             if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}  # (reversed: a name's first value)
with open(os.path.join(KIT, "web", "bars", "tabbar.css"), encoding="utf-8") as f:
    CSS = f.read().replace("__SIDES__", "32").replace("__WIDE_SIDES__", "120")
SYMBOLS = eval(compile(ast.Expression(given["SYMBOLS"]), "tabbar.py", "eval"), {"_LINE": ast.literal_eval(given["_LINE"])})
LINKS = "".join(f'<a href="#" data-tab="{n}"><svg viewBox="0 0 24 24">{s}</svg><span>{n.title()}</span></a>' for n, s in SYMBOLS.items() if n)
PAGE = f'<!doctype html><meta name="viewport" content="width=device-width"><style>{CSS}</style><body><nav id="kc-tabs">{LINKS}</nav>'
# the symbol's middle in the capsule, at rest and at eight moments of a turn
TURN = """(mini) => {
  document.documentElement.classList.toggle('kc-mini', mini);
  const a = document.querySelector('[data-tab=sync]'), svg = a.querySelector('svg'), nav = document.getElementById('kc-tabs');
  const mid = (e) => { const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; };
  a.classList.remove('kc-spin');
  document.getAnimations().forEach((m) => m.finish());
  const rest = mid(svg), other = mid(document.querySelector('[data-tab=stats] svg')), high = rest[1] - mid(nav)[1];
  a.classList.add('kc-spin');
  const turn = svg.getAnimations().find((m) => m.animationName === 'kc-tab-spin'), at = [], angles = [];
  turn.pause();
  for (let i = 0; i < 8; i++) { turn.currentTime = i * 125; at.push(mid(svg)); angles.push(getComputedStyle(svg).rotate); }
  a.classList.remove('kc-spin');
  return {off: Math.max(...at.map((p) => Math.hypot(p[0] - rest[0], p[1] - rest[1]))), angles: new Set(angles).size,
          high, level: rest[1] - other[1], wide: svg.getBoundingClientRect().width};
}"""
failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


async def main():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=os.environ.get("KC_CHROMIUM"))
        # (the small symbol's width: 24 px, 1.12 in a capsule at .76; sideways the capsule only gets lower)
        for name, size, small in (("upright", (393, 852), 24 * 1.12 * .76), ("sideways", (852, 393), 20)):
            pg = await browser.new_page(viewport={"width": size[0], "height": size[1]})
            await pg.set_content(PAGE)
            for mini in (False, True):
                got = await pg.evaluate(TURN, mini)
                what = f"{name}, {'small' if mini else 'large'}"
                check(f"{what}: Sync's symbol turns and its middle stays where it is", got["angles"] == 8 and got["off"] < .1, got)
                if mini:
                    check(f"{what}: the symbol in the middle of the capsule, in line with the others, its size as before",
                          abs(got["high"]) < 1 and abs(got["level"]) < .1 and abs(got["wide"] - small) < .1, got)
            await pg.close()
        await browser.close()


asyncio.run(main())
print("FAILED: " + ", ".join(failed) if failed else "all passed")
sys.exit(bool(failed))
