"""The kit's own pages in Settings, a function each: `appearance(page, phone)` puts its rows on the page.

`page` is an empty one (rows.Page or cards.Page, which take the same calls), `phone` the PhoneTab it belongs to, whose
`switch`, `choice` … bind a row to its setting (controls.py). phone.py lists the pages and says which is opened from
where. To add a setting: its default in config.py, a row here, and a step in apply.py if it is to show at once.
"""
