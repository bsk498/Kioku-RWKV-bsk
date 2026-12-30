"""What Kioku's kit offers an add-on on the phone (its api module): facts it has at hand, so that the
collection, which RWKV may be holding, needn't be asked, and the movements of its pages.

The add-on works without it: on a computer every question here is answered with None.
"""

from __future__ import annotations


def kit(what: str, *args):
    """The api's function of that name, called; None when there is no kit, or it can't say."""
    try:
        from kioku.custom import api

        return getattr(api, what)(*args)
    except Exception:
        return None
