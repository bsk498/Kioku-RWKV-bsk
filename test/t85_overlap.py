"""-85: nothing sits on anything else and there is room around it.
Every bar and page as the phone shows them, on a phone upright and on its side and on an
iPad, in both bar styles, light and dark: all that can be read or tapped is measured on the screen.

- no two of them cover each other, in one page or across the bars and the page between them;
- none is past the screen's edge, or under the island and the home indicator's corners;
- buttons in a bar take a tap on at least 40 px; what is written in a bar has at least 4 px between it;
- the Remaining Time box and the round ⋯ keep out of each other's way at every place offered;
- a page scrolled to its end shows its last row clear of the floating links.
Needs KIOKU_APP and KIOKU_REAL (ui39) and Playwright.

    python3 t85_overlap.py [phone|side|ipad] [OUT]     (no size: all three, beside each other)
"""
import asyncio
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
SIZES = {"phone": (462, 1002, 69), "side": (1002, 462, 0), "ipad": (965, 1388, 40)}  # (the pages' px at 85%)
WHICH = next((a for a in sys.argv[1:] if a in SIZES), "")
OUT = next((a for a in sys.argv[1:] if a not in SIZES), "")

if not WHICH:
    runs = [subprocess.Popen([sys.executable, __file__, k, *([OUT] if OUT else [])], stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True) for k in SIZES]
    bad = 0
    for k, r in zip(SIZES, runs):
        text = r.communicate()[0]
        print("\n".join(x for x in text.splitlines() if x.startswith(("ok", "FAIL", "Traceback")) or "passed" in x
                        or r.returncode not in (0, 1)))
        bad |= r.returncode
    sys.exit(1 if bad else 0)

sys.argv = [sys.argv[0]]
import paths  # noqa: E402
import screens84 as scr84  # noqa: E402

scr84.W, scr84.H, scr84.SAFE_TOP = SIZES[WHICH]
W, H, TOP = SIZES[WHICH]
import pages45  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + f"{WHICH}: {name}", "" if ok else detail)
    if not ok:
        FAILS.append(name)


# what can be read or tapped, on the screen: [page, name, left, top, right, bottom, button?]
FIND = """() => {
  const out = [], seen = [];
  const shown = (e) => { for (let x = e; x; x = x.parentElement) { const s = getComputedStyle(x);
      if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity < .05) return false; } return true; };
  const pick = 'a, button, [role=button], input, #kc-counts, #kc-timer, #time, #kc-name, #kc-large, #rt-bar, ' +
               '#kc-tools, .kc-status, #kc-time, #kc-net, #kc-batt, #kc-tcounts';
  document.querySelectorAll(pick).forEach(e => {
    if (!shown(e) || seen.some(s => s.contains(e))) return;
    let r = e.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return;
    const after = getComputedStyle(e, '::after');  // (a tap area larger than its symbol)
    const tap = r.height + (after.content !== 'none' && after.position === 'absolute' ? -parseFloat(after.top) - parseFloat(after.bottom) : 0);
    if (e.textContent.trim() && e.matches('a, #kc-large')) {  // (what is written: a link's padding is its tap area)
      const w = document.createRange(); w.selectNodeContents(e); const x = w.getBoundingClientRect(); if (x.width) r = x; }
    seen.push(e);
    out.push([(e.id || e.className || e.textContent.trim() || e.tagName).toString().slice(0, 24) + '·' + e.textContent.trim().slice(0, 12),
              r.left, r.top, r.right, r.bottom, e.matches('button') ? tap : 0]);
  });
  return out;
}"""


async def items(pg):
    got = []
    for f in pg.frames:
        if f.name not in ("top", "page", "bottom"):
            continue
        box = await pg.evaluate("n => { const r = document.querySelector('iframe[name=' + n + ']').getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }", f.name)
        for name, l, t, r, b, tap in await f.evaluate(FIND):
            l, r, t, b = l + box[0], r + box[0], t + box[1], b + box[1]
            if f.name == "page" and (t >= box[3] or b <= box[1]):
                continue  # scrolled out of sight
            got.append((f.name, name, l, max(t, box[1]), r, min(b, box[3]) if f.name == "page" else b, tap))
    return got


def covering(got, gap=0.0):
    bad = []
    for i, a in enumerate(got):
        for b in got[i + 1:]:
            g = gap if a[0] == b[0] != "page" else 0
            across, down = min(a[4], b[4]) - max(a[2], b[2]), min(a[5], b[5]) - max(a[3], b[3])
            if across > 1.5 - g and down > 1.5:
                bad.append((a[1], b[1], round(across, 1), round(down, 1)))
    return bad


def outside(got):
    return [(p, n, round(l), round(t), round(r), round(b)) for p, n, l, t, r, b, _k in got
            if l < 0 or r > W or b > H - 1 or (p == "top" and t < TOP - 1)]


async def main():
    from playwright.async_api import async_playwright

    styles = ("light", "dark", "classic", "theme")
    async with async_playwright() as p:
        browser = await paths.launch(p)
        for theme in styles:
            night, base = scr84.THEMES[theme]
            s = scr84.Screens(night, dict(base))
            for name in ("decks", "overview", "question", "answer", "scrolled"):
                if name in ("question", "answer"):
                    html = s.frame(s.top("review"), s.card(), s.answer_bar(), 120)
                else:
                    html = s.frame(s.top("deckBrowser" if name != "overview" else "overview"), s.overview() if name == "overview" else s.decks())
                ctx, pg = await scr84.open_frame(browser, html, 1)
                f = scr84.frame_of(pg, "page")
                if name in ("question", "answer"):
                    await review(pg, night, name)
                if name == "decks" and WHICH == "side":  # (a list longer than the screen passes under the links; -135: Search Decks
                    # over it leaves no room for what was studied either)
                    await f.evaluate("document.querySelectorAll('tr.deck').forEach((r, i) => i > 0 && r.remove());"
                                     " document.getElementById('studiedToday').remove()")
                if name == "scrolled":
                    await f.evaluate("window.scrollTo(0, 99999)")
                    await pg.wait_for_timeout(350)
                got = await items(pg)
                if name == "scrolled":  # (-88: what has been scrolled up passes behind the top capsule)
                    end = await pg.evaluate("document.querySelector('iframe[name=top]').getBoundingClientRect().bottom")
                    got = [g for g in got if g[0] != "page" or g[3] >= end]
                if OUT:
                    await pg.screenshot(path=os.path.join(OUT, f"{WHICH}-{theme}-{name}.png"))
                gap = 2 if theme == "classic" else 4  # (Classic's gap between the answers is a setting)
                bars = [g for g in got if g[0] != "page"]
                want = 6 if name in ("question", "answer") else 2
                check(f"{theme} {name}: {len(got)} parts, none on another", len(got) >= want and not covering(got), covering(got)[:5] or got)
                check(f"{theme} {name}: at least 4 px between what a bar says", not covering(bars, gap), covering(bars, gap)[:5])
                check(f"{theme} {name}: all inside the screen", not outside(got), outside(got)[:5])
                low = [(g[1], round(g[6])) for g in bars if g[6] and g[6] < (40 if theme != "classic" else 27)]
                check(f"{theme} {name}: a button in a bar takes a tap on at least 40 px (Classic: as set)", not low, low)
                await ctx.close()

        # the Remaining Time box at every place, with the round ⋯ on the card
        from kioku.custom.rwkv import rtpages

        s = scr84.Screens(False, {})
        html = s.frame(s.top("review"), s.card(), s.answer_bar(), 120)
        ctx, pg = await scr84.open_frame(browser, html, 1)
        await review(pg, False, "question")
        f = scr84.frame_of(pg, "page")
        for key, (_name, region, height) in rtpages.PLACES.items():
            height = 50 if height is None else height
            await f.evaluate("window.rtBar && rtBar.hide()")
            scr84.RT.clear()
            scr84.RT.update(bar_region=region, bar_region_landscape=region, column_vertical=height, column_vertical_landscape=height)
            await scr84.remaining_time(f)
            await pg.wait_for_timeout(350)
            got = await items(pg)
            box = [g for g in got if "rt-bar" in g[1]]
            check(f"Remaining Time {_name}: on the screen, clear of the ⋯ and the bars", len(box) == 1 and not covering(got)
                  and not outside(got), (len(box), covering(got), outside(got)))
            if OUT:
                await pg.screenshot(path=os.path.join(OUT, f"{WHICH}-rt-{key}.png"))
        await ctx.close()

        # -86: the due counts and the timer at every place, with the readout in the top bar
        side = "_side" if W >= 640 else ""
        for style in ("light", "classic"):
            night, base = scr84.THEMES[style]
            for c_at in ("top", "above", "left", "right"):
                for t_at in ("above", "left", "right"):
                    shape = ("round", "medium", "square")[N[0] % 3]
                    s = scr84.Screens(night, {**base, "pos_timer": "counts", "usage_bar": "cpu", "button_shape": shape,
                                              f"counts_at{side}": c_at, f"timer_at{side}": t_at})
                    html = s.frame(s.top("review"), s.card(), s.answer_bar(), 120)
                    ctx, pg = await scr84.open_frame(browser, html, 1)
                    await review(pg, night, "answer")
                    got = await items(pg)
                    bars = [g for g in got if g[0] != "page"]
                    counts = [g for g in got if "counts" in g[1]]
                    name = f"{style}, counts {c_at}, timer {t_at}, {shape}"
                    check(f"{name}: none on another, 4 px apart, on the screen",
                          len(counts) == 1 and counts[0][0] == ("top" if c_at == "top" else "bottom") and any("kc-timer" in g[1] for g in got)
                          and not covering(got) and not covering(bars, 2 if style == "classic" else 4) and not outside(got),
                          (counts, covering(got), covering(bars, 4), outside(got)))
                    if WHICH != "phone" and style == "light":
                        ease = [g for g in got if g[6] and g[0] == "bottom" and "kc-" not in g[1]]
                        mid = (min(g[2] for g in ease) + max(g[4] for g in ease)) / 2
                        check(f"{name}: the answer buttons in the middle", len(ease) == 4 and abs(mid - W / 2) < 1.5, (len(ease), mid, W / 2))
                    if OUT:
                        await pg.screenshot(path=os.path.join(OUT, f"{WHICH}-{style}-{c_at}-{t_at}.png"))
                    await ctx.close()
        # -87: every size of the answer bar at its most and its least, in both styles
        from kioku.custom.review import barsettings

        for style in ("light", "classic"):
            night, base = scr84.THEMES[style]
            for most in (True, False):
                for labels in (True, False):
                    cap = "cap_" if style == "light" else ""
                    sizes = {cap + k: (r[2] if most else r[1]) for rows in barsettings.SIZE_ROWS.values() for k, r in rows.items()}
                    s = scr84.Screens(night, {**base, **sizes, "pos_timer": "counts", "show_labels": labels})
                    html = s.frame(s.top("review"), s.card(), s.answer_bar(), 120)
                    ctx, pg = await scr84.open_frame(browser, html, 1)
                    await review(pg, night, "answer")
                    got = await items(pg)
                    bars = [g for g in got if g[0] == "bottom"]
                    cut = await scr84.frame_of(pg, "bottom").evaluate("""() => [...document.querySelectorAll('#middle button')].filter(b =>
                        b.scrollHeight > b.clientHeight + 1 || [...b.children].some(c => c.scrollWidth > c.clientWidth + 1)).map(b => b.textContent.trim())""")
                    name = f"{style}, {'largest' if most else 'smallest'} sizes, labels {'on' if labels else 'off'}"
                    check(f"{name}: none on another, on the screen, nothing cut off", len(bars) >= 6 and not covering(got) and not outside(got) and not cut,
                          (covering(got)[:4], outside(got)[:4], cut))
                    if OUT:
                        await pg.screenshot(path=os.path.join(OUT, f"{WHICH}-{style}-size-{'most' if most else 'least'}-{labels}.png"))
                    await ctx.close()
        await browser.close()


async def review(pg, night, side):
    f, b = scr84.frame_of(pg, "page"), scr84.frame_of(pg, "bottom")
    cls = "card card1 mobile" + (" nightMode night_mode" if night else "")
    await f.evaluate(f"_showQuestion({json.dumps(scr84.QUESTION)}, {json.dumps(scr84.ANSWER)}, {json.dumps(cls)}, 'question:1:1')")
    await b.evaluate(f"showQuestion({json.dumps(pages45.QUESTION)}, 60)")
    await pg.wait_for_timeout(200)
    if side == "answer":
        await f.evaluate(f"_showAnswer({json.dumps(scr84.ANSWER)}, null, 'answer:1:1')")
        await b.evaluate(f"showAnswer({json.dumps(pages45.answer_buttons())})")
    h = await b.evaluate("document.documentElement.offsetHeight")
    await pg.evaluate(f"""(h) => {{ const b = document.querySelector('iframe[name=bottom]');
        b.style.height = h + 'px'; b.style.top = ({H} - h) + 'px'; }}""", h)
    await scr84.settle(pg)
    await pg.wait_for_timeout(250)


if OUT:
    os.makedirs(OUT, exist_ok=True)
asyncio.run(main())
print(f"{WHICH}: {N[0] - len(FAILS)} of {N[0]} passed")
sys.exit(1 if FAILS else 0)
