"""The look before -84, for the tests of what it was made of: each key's switch off by default.

    import old84; old84.look("browse_list", bar_style="classic")
"""
from __future__ import annotations

OFF = {"card_audio": True}


def look(*keys: str, **values) -> None:  # noqa: ANN003
    import kioku.custom as custom

    new = {**{k: OFF.get(k, False) for k in keys}, **values}
    custom.config.DEFAULTS.update(new)
    import aqt

    if getattr(aqt, "mw", None) is not None and getattr(aqt.mw, "pm", None) is not None:
        custom.config.save(new)  # (a collection already open has every setting saved)
