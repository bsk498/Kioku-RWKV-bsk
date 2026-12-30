"""What features put into Anki's pages, and what the pages say back, as core/pages.py does both.

    part("Reviewer", gestures, cardpage).body       what these modules add to the card's page
    say("kc-undo", reviewer)                        pycmd("kc-undo") in that page
"""
import types
import unittest.mock as mock


def screen(name, **has):
    """An object of a class of this name: what the kit knows a page's screen by."""
    return type(name, (), has)()


def part(context, *modules):
    """The page's content after the parts of these modules (all of the kit's: none named)."""
    from kioku.custom.core import pages

    if isinstance(context, str):
        context = screen(context)
    content = types.SimpleNamespace(head="", body="", css=[], js=[])
    names = {m.__name__ for m in modules}
    with mock.patch.object(pages, "_dressers", [d for d in pages._dressers if not names or d[1].__module__ in names]):
        pages._dress(content, context)
    return content


def say(message, context=None):
    from kioku.custom.core import pages

    return pages._hear((False, None), message, context)
