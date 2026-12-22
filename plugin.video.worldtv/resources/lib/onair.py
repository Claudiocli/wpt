# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""What is on air now and next, from World TV's own guide (pure Python).

At every update of the TV lists, build_index() reads the (already filtered)
guide.xml once and saves a small onair.json: for each numbered channel the
programmes of the next hours. Showing "now / next" later only needs that
small file, not the multi-megabyte guide.
"""

import io
import json
import os
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

HORIZON_HOURS = 36          # programmes starting later than this are not kept
LOOKBACK_SECONDS = 3600     # programmes that ended longer ago are dropped
MAX_PROGRAMMES = 40         # per channel
DESCRIPTION_LIMIT = 240


def parse_time(text):
    """XMLTV time ('20261222210000 +0100') -> UTC timestamp; None if unreadable."""
    text = (text or "").strip()
    try:
        if " " in text:
            moment = datetime.strptime(text, "%Y%m%d%H%M%S %z")
        else:
            moment = datetime.strptime(text[:14], "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    return int(moment.timestamp())


def _read_programmes(guide_path, wanted_ids, now):
    """{epg id: [[start, stop, title, description]]} sorted by time."""
    result = {}
    limit_old, limit_new = now - LOOKBACK_SECONDS, now + HORIZON_HOURS * 3600
    with io.open(guide_path, "rb") as handle:
        for _, elem in ET.iterparse(handle, events=("end",)):
            if elem.tag == "programme":
                cid = elem.get("channel")
                start, stop = parse_time(elem.get("start")), parse_time(elem.get("stop"))
                if cid in wanted_ids and start and stop and stop > limit_old and start < limit_new:
                    title = (elem.findtext("title") or "").strip()
                    desc = (elem.findtext("desc") or "").strip()
                    if len(desc) > DESCRIPTION_LIMIT:
                        desc = desc[:DESCRIPTION_LIMIT - 1].rstrip() + "…"
                    result.setdefault(cid, []).append([start, stop, title, desc])
                elem.clear()
    for programmes in result.values():
        programmes.sort()
        del programmes[MAX_PROGRAMMES:]
    return result


def build_index(rows, epg_ids, guide_path, now=None):
    """rows: [(number, Channel, groups)] as written to channels.m3u.

    epg_ids: {stream url: guide channel id}. Channels without a guide are kept
    with an empty programme list, so the "on air" screen still lists them.
    """
    now = int(now or time.time())
    wanted = set(epg_ids.get(channel.url) for _, channel, _ in rows) - {None}
    programmes = _read_programmes(guide_path, wanted, now) if wanted and os.path.isfile(guide_path) else {}
    channels = []
    for number, channel, _groups in rows:
        channels.append({
            "number": number,
            "name": channel.name,
            "channel": channel.to_dict(),
            "programmes": programmes.get(epg_ids.get(channel.url), []),
        })
    return {"generated": now, "channels": channels}


def write_index(path, index):
    tmp = path + ".tmp"
    with io.open(tmp, "w", encoding="utf-8") as handle:
        json.dump(index, handle, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)


def load_index(path):
    """The saved index, or None when missing or broken."""
    try:
        with io.open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if isinstance(data, dict) and isinstance(data.get("channels"), list):
            return data
    except (IOError, OSError, ValueError):
        pass
    return None


def now_next(programmes, now):
    """(current, next): each [start, stop, title, description] or None."""
    current = following = None
    for programme in programmes:
        start, stop = programme[0], programme[1]
        if start <= now < stop:
            current = programme
        elif start > now and following is None:
            following = programme
    return current, following


def percent(programme, now):
    """How much of the programme has been broadcast, 0-100."""
    start, stop = programme[0], programme[1]
    if stop <= start:
        return 0
    return max(0, min(100, int(100 * (now - start) / float(stop - start))))


def clock(timestamp):
    """'21:20' in the device's local time."""
    return time.strftime("%H:%M", time.localtime(timestamp))
