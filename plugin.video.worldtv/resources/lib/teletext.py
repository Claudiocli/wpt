# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Layout of the teletext-style "on air" pages (pure Python, no Kodi).

Pages are numbered like on teletext: P100 is the first one, P101 the next, ...
A page holds ROWS_PER_PAGE channels; every row is already cut to the width of
its column, so the window only has to place the texts.
"""

from . import onair

FIRST_PAGE = 100
ROWS_PER_PAGE = 14
WIDTH_NAME = 22
WIDTH_NOW = 38
WIDTH_NEXT = 34


def cut(text, width):
    text = " ".join((text or "").split()).upper()
    return text if len(text) <= width else text[:width - 1].rstrip() + "…"


def page_count(entries):
    return max(1, -(-len(entries) // ROWS_PER_PAGE))


def page_label(page):
    """P100 for the first page (page is 0-based)."""
    return "P%d" % (FIRST_PAGE + page)


def clamp(page, entries):
    return max(0, min(page, page_count(entries) - 1))


def rows_for_page(entries, page, now):
    """The rows of a page: dicts number, name, now, next and the channel entry."""
    page = clamp(page, entries)
    rows = []
    for entry in entries[page * ROWS_PER_PAGE:(page + 1) * ROWS_PER_PAGE]:
        current, following = onair.now_next(entry.get("programmes") or [], now)
        if current:
            now_text = "%s %s" % (onair.clock(current[0]), current[2])
        else:
            now_text = "--:--"
        next_text = "%s %s" % (onair.clock(following[0]), following[2]) if following else ""
        rows.append({
            "number": str(entry["number"]),
            "name": cut(entry["name"], WIDTH_NAME),
            "now": cut(now_text, WIDTH_NOW),
            "next": cut(next_text, WIDTH_NEXT),
            "entry": entry,
        })
    return rows


def move(page, row, key, entries, now):
    """New (page, row) after "up" / "down" / "left" / "right"; None if nothing changes."""
    rows = len(rows_for_page(entries, page, now))
    pages = page_count(entries)
    if key == "down":
        if row + 1 < rows:
            return page, row + 1
        return ((page + 1) % pages, 0) if pages > 1 else None
    if key == "up":
        if row > 0:
            return page, row - 1
        if pages > 1:
            new_page = (page - 1) % pages
            return new_page, len(rows_for_page(entries, new_page, now)) - 1
        return None
    if key in ("left", "right"):
        if pages == 1:
            return None
        new_page = (page + (1 if key == "right" else -1)) % pages
        return new_page, min(row, len(rows_for_page(entries, new_page, now)) - 1)
    return None
