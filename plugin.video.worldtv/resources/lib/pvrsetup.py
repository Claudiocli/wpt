# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Automatic set-up of IPTV Simple Client for Kodi's TV section.

Steps (each change is confirmed by the user in plugin.py):
  1. install pvr.iptvsimple if missing
  2. disable the other PVR clients (they would add their own channels)
  3. back up IPTV Simple's configuration and replace it with one that reads
     World TV's channels.m3u and guide.xml
  4. restart IPTV Simple (disable + enable) so it loads the new lists

Kodi 20+ keeps PVR settings in "instance-settings-<n>.xml" files; Kodi 19
uses the add-on's normal settings.
"""

import glob
import json
import os
import shutil
import time
from xml.sax.saxutils import escape

PVR_ID = "pvr.iptvsimple"

# Setting ids of pvr.iptvsimple (unknown ids are simply ignored by Kodi).
LOCAL_PATH = "0"


def pvr_settings(m3u_path, epg_path):
    """Settings that make IPTV Simple read World TV's local files."""
    return [
        ("m3uPathType", LOCAL_PATH),
        ("m3uPath", m3u_path),
        ("m3uCache", "false"),
        ("m3uRefreshMode", "1"),            # reload periodically...
        ("m3uRefreshIntervalMins", "60"),   # ...every hour, picks up our updates
        ("epgPathType", LOCAL_PATH),
        ("epgPath", epg_path),
        ("epgCache", "false"),
        ("logoFromEpg", "0"),               # keep the playlist logos
    ]


def build_instance_settings(name, m3u_path, epg_path):
    """Content of instance-settings-1.xml (Kodi 20+)."""
    rows = [("kodi_addon_instance_name", name), ("kodi_addon_instance_enabled", "true")]
    rows.extend(pvr_settings(m3u_path, epg_path))
    lines = ['<settings version="2">']
    lines.extend('    <setting id="%s">%s</setting>' % (key, escape(value)) for key, value in rows)
    lines.append("</settings>")
    return "\n".join(lines) + "\n"


def write_instance_settings(pvr_data_dir, content):
    """Back up the folder, remove old instances, write ours. Returns backup path."""
    backup = None
    if os.path.isdir(pvr_data_dir) and os.listdir(pvr_data_dir):
        backup = "%s.backup-%s" % (pvr_data_dir.rstrip("/\\"), time.strftime("%Y%m%d-%H%M%S"))
        shutil.copytree(pvr_data_dir, backup)
    if not os.path.isdir(pvr_data_dir):
        os.makedirs(pvr_data_dir)
    for old in glob.glob(os.path.join(pvr_data_dir, "instance-settings-*.xml")):
        os.remove(old)
    path = os.path.join(pvr_data_dir, "instance-settings-1.xml")
    with open(path + ".tmp", "w", encoding="utf-8") as handle:
        handle.write(content)
    os.replace(path + ".tmp", path)
    return backup


# -- Kodi side ----------------------------------------------------------------------

def _jsonrpc(xbmc, method, params):
    request = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    return json.loads(xbmc.executeJSONRPC(json.dumps(request)))


# Kodi 19+ names the type "kodi.pvrclient"; older versions "xbmc.pvrclient".
PVR_TYPES = ("kodi.pvrclient", "xbmc.pvrclient")


def enabled_pvr_clients(xbmc):
    found = {}
    for addon_type in PVR_TYPES:
        try:
            reply = _jsonrpc(xbmc, "Addons.GetAddons",
                             {"type": addon_type, "enabled": True, "properties": ["name"]})
        except Exception:  # a type this Kodi does not know
            continue
        for addon in (reply.get("result") or {}).get("addons") or []:
            found[addon["addonid"]] = addon.get("name") or addon["addonid"]
    return sorted(found.items())


def set_enabled(xbmc, addon_id, enabled):
    reply = _jsonrpc(xbmc, "Addons.SetAddonEnabled", {"addonid": addon_id, "enabled": enabled})
    return reply.get("result") == "OK"


def read_instance_settings(pvr_data_dir):
    """{file name: {setting id: value}} for IPTV Simple's configuration files."""
    import xml.etree.ElementTree as ET
    result = {}
    names = sorted(glob.glob(os.path.join(pvr_data_dir, "instance-settings-*.xml")))
    names += [p for p in [os.path.join(pvr_data_dir, "settings.xml")] if os.path.isfile(p)]
    for path in names:
        try:
            root = ET.parse(path).getroot()
            result[os.path.basename(path)] = dict((e.get("id"), e.text or "") for e in root.iter("setting"))
        except Exception as exc:  # a broken file is exactly what we want to see
            result[os.path.basename(path)] = {"ERROR": str(exc)}
    return result


def log_problems(log_path, limit=12, tail_bytes=400 * 1024):
    """Last error/warning lines of kodi.log about PVR, IPTV Simple, World TV or playback."""
    try:
        with open(log_path, "rb") as handle:
            handle.seek(0, os.SEEK_END)
            handle.seek(max(0, handle.tell() - tail_bytes))
            lines = handle.read().decode("utf-8", errors="replace").splitlines()
    except (IOError, OSError):
        return []
    wanted = ("pvr", "iptvsimple", "worldtv", "epg", "inputstream", "adaptive", "ffmpeg", "videoplayer", "hls")
    found = [l for l in lines if ("ERROR" in l or "WARNING" in l) and any(w in l.lower() for w in wanted)]
    return [l[-220:] for l in found[-limit:]]
