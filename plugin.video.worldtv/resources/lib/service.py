# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Background service: keeps the live TV channel list and guide up to date."""

import xbmc

from .plugin import Plugin, log

CHECK_EVERY = 30 * 60  # seconds


def run():
    monitor = xbmc.Monitor()
    if monitor.waitForAbort(30):  # let Kodi finish starting up
        return
    while not monitor.abortRequested():
        try:
            Plugin(["plugin://plugin.video.worldtv/", "-1", ""]).tv_auto_refresh()
        except Exception as exc:  # never let the service die
            log("Live TV refresh failed: %s" % exc, xbmc.LOGERROR)
        if monitor.waitForAbort(CHECK_EVERY):
            break
