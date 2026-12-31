"""What the tabs are made of: tiles, cards, tables."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from ..formats import esc
from . import charts

# what a figure per answer is called and coloured, wherever answers are drawn by kind. In this order colours that a
# colour-blind eye takes for each other don't touch
KINDS = [("Review", "rev"), ("New", "new"), ("Learning", "lrn")]
NOT_SAVING = "Nothing is kept for it while Save Data is off."
ROOMY = 560  # px: a card this wide has room for a long table's words beside its figures


def median(values: Iterable) -> float | None:
    return percentile(values, 0.5)


def percentile(values: Iterable, share: float) -> float | None:
    ranked = sorted(v for v in values if v is not None)
    return ranked[min(len(ranked) - 1, int(share * len(ranked)))] if ranked else None


def tile(label: str, value: str, below: str = "", el_id: str = "") -> str:
    """A figure with its name. With an id, tile_inside can be put into it later."""
    own = f' id="{el_id}"' if el_id else ""
    return f'<div class="tile"{own}>{tile_inside(label, value, below)}</div>'


def tile_inside(label: str, value: str, below: str = "") -> str:
    sub = f'<div class="sub">{esc(below)}</div>' if below else ""
    return f'<div class="lab">{esc(label)}</div><div class="val">{esc(value)}</div>{sub}'


def tiles(*made: str) -> str:
    """In whole rows, where there is room for more than two."""
    n = len(made)
    return f'<div class="tiles" style="--in-a-row:{n if n < 6 else -(-n // 2)}">{"".join(made)}</div>'


def top(said: str, *buttons: str) -> str:
    """The row a tab begins with: what it is of, and what can be done with it. HTML."""
    return f'<div class="top"><span>{said}</span><span class="acts">{"".join(buttons)}</span></div>'


def figures(*of: tuple[str, str, str]) -> str:
    """A card's own figures in a row: (name, value, the colour of COLORS that stands for it in the chart or "")."""
    made = "".join(
        f'<div><div class="lab">{f"<i class={color}></i>" if color else ""}{esc(name)}</div>'
        f'<div class="val">{esc(value)}</div></div>'
        for name, value, color in of
    )
    return f'<div class="figures">{made}</div>'


def card(title: str, body: str, note: str = "", tools: str = "") -> str:
    """note and tools (what stands at the right of the title) are HTML."""
    below = f'<p class="note">{note}</p>' if note else ""
    return f'<section class="card"><header><h2>{esc(title)}</h2>{tools}</header>{body}{below}</section>'


def beside(left: str, right: str) -> str:
    """Two cards in a row, one under the other in a narrow window."""
    return f'<div class="grid2">{left}{right}</div>'


def empty(html: str) -> str:
    """Said in the place of a chart or a tab."""
    return f'<div class="empty-msg">{html}</div>'


def button(label: str, message: str, tip: str = "") -> str:
    title = f' title="{esc(tip)}"' if tip else ""
    return f'<button class="btn" onclick="pycmd(\'{message}\')"{title}>{esc(label)}</button>'


def segments(options: Iterable[tuple[str, str, bool]]) -> str:
    """One of a few, as the range is chosen: (its name, what a tap does in the page's script, whether it is on)."""
    buttons = "".join(
        f'<button class="seg{" on" if on else ""}" aria-pressed="{str(on).lower()}" onclick="{action}">{esc(name)}'
        "</button>"
        for name, action, on in options
    )
    return f'<div class="segs">{buttons}</div>'


def range_picker(tab: str, current: int, options: Sequence[int] = (30, 90, 365)) -> str:
    """How many days the tab looks back."""
    return segments((f"{o}d", f"pycmd('rt:range:{tab}:{o}')", o == current) for o in options)


def pill(text: str, tone: str = "") -> str:
    """tone: "good" (green), "bad" (red) or none (grey)."""
    return f'<span class="pill{" " + tone if tone else ""}">{text}</span>'


def table(names: Sequence[str], rows: Iterable[Sequence[str]], words: int = 1, over: bool = False) -> str:
    """names: the header. Its first columns are words, the others figures (at the right). over: of a card beside
    another; where that is narrow the words of a row stand over its figures, or some would be out of sight. A row with
    one more cell than names has its class first (dim). HTML."""
    split = over and charts.half_width() < ROOMY
    out = [_row("th", names[words:] if split else names, 1 if split else words)]
    for cells in rows:
        cls, cells = ("", cells) if len(cells) == len(names) else (cells[0], cells[1:])
        if split:
            said = " · ".join(filter(None, cells[:words]))
            out.append(f'<tr class="name {cls}"><td colspan="{len(names) - words}">{said}</td></tr>')
        out.append(_row("td", cells[words:] if split else cells, 1 if split else words, cls))
    return f'<table class="t">{"".join(out)}</table>'


def grouped(
    names: Sequence[str], rows: Iterable[tuple[str, Sequence[str]]], width: int, attributes: str = "", cls: str = ""
) -> str:
    """A table whose rows can be tapped, or hidden: each is a tbody. The first cell of a row is words, and stands over
    the others where the card isn't wide. rows: (the tbody's attributes, its cells, or a single one that takes the
    row). width: of the card inside, px. HTML."""
    split = width < ROOMY
    out = []
    for own, cells in rows:
        if len(cells) == 1:
            made = f'<tr><td colspan="{len(names) - split}">{cells[0]}</td></tr>'
        elif split:
            made = f'<tr class="name"><td colspan="{len(names) - 1}">{cells[0]}</td></tr>{_row("td", cells[1:], 0)}'
        else:
            made = _row("td", cells, 1)
        out.append(f"<tbody {own}>{made}</tbody>")
    classes = " ".join(filter(None, ("t rows", "split" if split else "", cls)))
    head = _row("th", names[1:] if split else names, 0 if split else 1)
    return f'<table class="{classes}" {attributes}><thead>{head}</thead>{"".join(out)}</table>'


def _row(tag: str, cells: Sequence[str], words: int, cls: str = "") -> str:
    made = "".join(f"<{tag}{'' if i < words else ' class=num'}>{c}</{tag}>" for i, c in enumerate(cells))
    return f"<tr{f' class={cls}' if cls else ''}>{made}</tr>"
