"""The bar on the card (web/bar.js and the files it names draw it), and the estimate on the overview.

The page works the clock out by itself; Python sends it numbers when a card shows, is flipped, or something
landed in the background. Settings: bar_enabled and those of DISPLAY_KEYS, overview_estimate.
"""

from __future__ import annotations

import json
import time
from functools import cache

from . import config
from .estimate import Estimator
from .files import web_text
from .formats import clock, duration
from .tasks import log
from .today import TODAY_FIELDS

FINISH = "rt-rwkv-finish"  # the element of the estimate on the overview
SCRIPTS = ("bar-fields.js", "bar-place.js", "bar-touch.js", "bar.js")

# the settings the page needs, all with each update: it draws a card's bar from nothing else
DISPLAY_KEYS = (
    "bar_fields",
    "bar_region",
    "bar_region_landscape",
    "bar_progress",
    "bar_font_size",
    "bar_opacity",
    "label_color",
    "value_color",
    "clock_24h",
    "column_vertical",
    "column_vertical_landscape",
    "bar_x",
    "bar_x_landscape",
    "bar_snap",
    "bar_tuck",
    "bar_away",
    "bar_away_y",
    "column_background",
    "daily_goal_minutes",
    "prog_pass_color",
    "prog_again_color",
    "prog_learn_color",
    "prog_new_color",
    "prog_track_color",
    "prog_style",
    "prog_solid_color",
)


@cache
def script() -> str:
    """The bar's script, whose parts share one scope of their own. It goes into the page itself: four more files for the
    page to ask for would be in the way of a review's first card."""
    return "(() => {\n" + "\n".join(web_text(name) for name in SCRIPTS) + "})();\n"


def display_conf(conf: dict) -> dict:
    return {k: conf[k] for k in DISPLAY_KEYS}


def needs_today(conf: dict) -> bool:
    """Whether the bar shows anything read from today's review log (today.py)."""
    return bool(conf["bar_progress"]) or any(f in TODAY_FIELDS for f in conf["bar_fields"])


class Bar:
    def __init__(self, mw, estimator: Estimator, package: str):
        self.mw = mw
        self.est = estimator
        self.base = f"/_addons/{package}/web"
        self._overview: tuple | None = None  # the counts the deck's page was drawn with
        self.hidden = False  # toggled with the hide/show shortcut

    def on_webview_content(self, web_content, context) -> None:
        from aqt.reviewer import Reviewer

        if isinstance(context, Reviewer):  # always load; the setting just hides it
            web_content.css.append(f"{self.base}/bar.css")
            web_content.head += f"<script>{script()}</script>"

    def refresh(self) -> None:
        mw = self.mw
        if mw.state != "review" or not getattr(mw.reviewer, "web", None):
            return
        conf = config.get()
        if not conf["bar_enabled"] or self.hidden:
            mw.reviewer.web.eval("window.rtBar && rtBar.hide()")
            return
        # Swiped off the screen it is a tab without numbers. The estimate is still worked out: the dashboard
        # draws how it went over the session.
        away = conf["bar_tuck"] and conf["bar_away"]
        try:
            data = self.est.snapshot(today=not away and needs_today(conf))
        except Exception as e:
            log("estimate failed:", e)
            if not away:
                return
        shown = json.dumps(display_conf(conf))
        if away:
            mw.reviewer.web.eval(f"window.rtBar && rtBar.away({shown})")
            return
        if data["segments"] is not None and not conf["bar_progress"]:
            data = {**data, "segments": None}  # (up to 400 answers) only for the strip that draws them
        mw.reviewer.web.eval(f"window.rtBar && rtBar.update({json.dumps(data)}, {shown})")

    def on_overview(self, overview, content) -> None:
        """The hook overview_will_render_content: "About 42m to finish today's cards"."""
        conf = config.get()
        if not conf["overview_estimate"]:
            return
        try:
            est = self.est.deck_estimate()
        except Exception as e:
            log("overview estimate failed:", e)
            return
        self._overview = est["counts"] if est and sum(est["counts"]) > 0 else None
        if self._overview:
            html = overview_html(est["remaining"], est["avgp"], conf["clock_24h"])
            content.table += f'<div id="{FINISH}">{html}</div>'

    def landed(self) -> None:
        """Something the estimate lacked is there."""
        if self.mw.state != "overview":
            self.refresh()
        elif self._overview:
            est = self.est.deck_estimate(counts=self._overview)
            html = overview_html(est["remaining"], est["avgp"], config.get()["clock_24h"])
            self.mw.web.eval(f"(e=>{{if(e)e.innerHTML={json.dumps(html)}}})(document.getElementById('{FINISH}'))")


def overview_html(remaining: float, mean_r: float | None, h24: bool) -> str:
    done = clock(time.time() + remaining, h24) if remaining < 86400 else "tomorrow"

    def piece(html: str) -> str:  # it wraps whole on a narrow screen
        return f'<span style="display:inline-block;white-space:nowrap">{html}</span>'

    text = piece(f"About <b>{duration(remaining)}</b> to finish today's cards") + " " + piece(f"(done ≈ {done})")
    if mean_r is not None:
        text += " · " + piece(f"expected recall <b>{round(100 * mean_r)}%</b>")
    return (
        '<div style="margin:0.9em auto 0;max-width:30em;padding:0 12px;font-size:0.95em;'
        f'opacity:0.85;text-align:center;line-height:1.45">{text}</div>'
    )
