# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Optional full debug log.

Normal messages go to Kodi's log as before. When the setting "Full debug log"
is on, EVERYTHING (also the fine-grained debug() lines and tracebacks) is also
appended to <profile>/debug.log, with a time stamp, and mirrored to kodi.log
at INFO level (Kodi hides its own DEBUG lines unless Kodi debugging is on).
The file is cut at about 1 MB (the old half is kept as debug.log.1).
Addresses are cleaned of passwords and tokens before they are written.
"""

import io
import os
import re
import time
import traceback

try:
    import xbmc
except ImportError:  # used outside Kodi (tools, tests)
    xbmc = None

MAX_BYTES = 1000 * 1000
PREFIX = "[plugin.video.worldtv] "
# Kodi 19+ log levels (xbmc.LOGDEBUG .. xbmc.LOGERROR)
DEBUG, INFO, WARNING, ERROR = 0, 1, 2, 3
LEVEL_NAMES = {DEBUG: "DEBUG", INFO: "INFO", WARNING: "WARNING", ERROR: "ERROR"}

_state = {"path": None, "enabled": False}

_SECRET_QUERY = re.compile(r"((?:token|key|apikey|api_key|password|passwd|pass|pwd|secret|auth|sig|"
                           r"signature|hdnts|hdnea)=)[^&\s\"']+", re.I)
_USERINFO = re.compile(r"(https?://)[^/@\s]+@")


def redact(text):
    text = _USERINFO.sub(r"\1***@", str(text))
    return _SECRET_QUERY.sub(r"\1***", text)


def configure(path, enabled):
    _state["path"], _state["enabled"] = path, bool(enabled)


def enabled():
    return bool(_state["enabled"] and _state["path"])


def _append(line):
    path = _state["path"]
    try:
        folder = os.path.dirname(path)
        if folder and not os.path.isdir(folder):
            os.makedirs(folder)
        if os.path.isfile(path) and os.path.getsize(path) > MAX_BYTES:
            os.replace(path, path + ".1")
        with io.open(path, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except (IOError, OSError):
        pass  # logging must never break the add-on


def write(message, level=None):
    """Kodi log always; the file as well when the debug log is on."""
    level = INFO if level is None else level
    text = redact(message)
    if xbmc is not None and (level != DEBUG or enabled()):
        xbmc.log(PREFIX + text, INFO if level == DEBUG else level)
    if enabled():
        _append("%s %-7s %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), LEVEL_NAMES.get(level, "INFO"), text))


def debug(message):
    write(message, DEBUG)


def exception(context):
    """Log the current exception with its traceback (always to the Kodi log)."""
    trace = traceback.format_exc()
    write("%s\n%s" % (context, trace.rstrip()), ERROR)


def tail(path, count=300):
    """The last ``count`` lines of the debug log (empty list when none)."""
    try:
        with io.open(path, "r", encoding="utf-8", errors="replace") as handle:
            return handle.read().splitlines()[-count:]
    except (IOError, OSError):
        return []


def size(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def clear(path):
    for candidate in (path, path + ".1"):
        try:
            os.remove(candidate)
        except OSError:
            pass
