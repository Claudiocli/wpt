# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Teletext-style "on air" window: black page, page number on top, coloured
footer. Built from plain Kodi controls (no skin file); the layout itself is
in teletext.py. Arrows move, left/right change page, OK plays, Back closes."""

import os
import time

import xbmcgui

from . import debuglog, teletext

BLACK, WHITE, YELLOW, CYAN = "FF000000", "FFFFFFFF", "FFFFFF00", "FF00FFFF"
GREEN, RED, BLUE = "FF00FF00", "FFFF0000", "FF0000FF"
SELECTED = "FF0000CC"
ROW_TOP, ROW_HEIGHT = 96, 32
COLUMNS = (("number", 28, 56, YELLOW), ("name", 92, 270, WHITE),
           ("now", 372, 480, CYAN), ("next", 860, 400, GREEN))

KEYS = {xbmcgui.ACTION_MOVE_UP: "up", xbmcgui.ACTION_MOVE_DOWN: "down",
        xbmcgui.ACTION_MOVE_LEFT: "left", xbmcgui.ACTION_MOVE_RIGHT: "right"}
CLOSE = (xbmcgui.ACTION_PREVIOUS_MENU, xbmcgui.ACTION_NAV_BACK)


class TeletextWindow(xbmcgui.Window):
    """entries: the "channels" list of onair.json; on_play(entry) starts a channel."""

    def __init__(self, entries, on_play, texture, title, footer):
        super(TeletextWindow, self).__init__()
        debuglog.debug("teletext_ui: building window for %d channels" % len(entries))
        self.entries, self.on_play = entries, on_play
        self.page, self.row = 0, 0
        self.now = int(time.time())

        def box(x, y, w, h, color):
            image = xbmcgui.ControlImage(x, y, w, h, texture, colorDiffuse="0x" + color)
            self.addControl(image)
            return image

        def label(x, y, w, text, color, align=0):
            ctl = xbmcgui.ControlLabel(x, y, w, ROW_HEIGHT, text, textColor="0x" + color, alignment=align)
            self.addControl(ctl)
            return ctl

        box(0, 0, 1280, 720, BLACK)
        self.cursor = box(16, ROW_TOP, 1248, ROW_HEIGHT, SELECTED)
        self.page_label = label(28, 16, 160, "", WHITE)
        label(440, 16, 400, title, YELLOW, align=2)  # centred
        self.clock_label = label(1000, 16, 252, "", WHITE, align=1)  # right
        label(28, 60, 560, "", WHITE)
        self.cells = []
        for i in range(teletext.ROWS_PER_PAGE):
            y = ROW_TOP + i * ROW_HEIGHT
            self.cells.append(dict((key, label(x, y, w, "", color)) for key, x, w, color in COLUMNS))
        for i, (color, text) in enumerate(zip((RED, GREEN, YELLOW, CYAN), footer)):
            x = 16 + i * 313
            box(x, 664, 300, 40, color)
            label(x, 668, 300, text, BLACK, align=2)
        self.draw()
        debuglog.debug("teletext_ui: %d controls added" % len(self.controls if hasattr(self, "controls") else []))

    def draw(self):
        rows = teletext.rows_for_page(self.entries, self.page, self.now)
        self.page_label.setLabel(teletext.page_label(self.page))
        self.clock_label.setLabel(time.strftime("%H:%M", time.localtime(self.now)))
        for i, cells in enumerate(self.cells):
            for key, ctl in cells.items():
                ctl.setLabel(rows[i][key] if i < len(rows) else "")
        self.row = min(self.row, len(rows) - 1) if rows else 0
        self.cursor.setPosition(16, ROW_TOP + self.row * ROW_HEIGHT)

    def onAction(self, action):
        action_id = action.getId()
        debuglog.debug("teletext_ui: action %s (page %s row %s)" % (action_id, self.page, self.row))
        if action_id in CLOSE:
            return self.close()
        if action_id == xbmcgui.ACTION_SELECT_ITEM:
            rows = teletext.rows_for_page(self.entries, self.page, self.now)
            if rows:
                debuglog.debug("teletext_ui: play %s" % rows[self.row]["entry"].get("name"))
                self.close()
                self.on_play(rows[self.row]["entry"])
            return
        key = KEYS.get(action_id)
        if key:
            self.now = int(time.time())
            moved = teletext.move(self.page, self.row, key, self.entries, self.now)
            if moved:
                self.page, self.row = moved
            self.draw()


def texture_path(addon_path):
    return os.path.join(addon_path, "resources", "media", "tt_white.png")
