# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Country-specific TV data: channel numbers (LCN), regions and genres.

The data lives in resources/data/tv/<country>.json (see tools/gen_tv_data.py).
Today only Italy has a file: 1 Rai 1, 2 Rai 2 ... 5 Canale 5, and the local
channels of the chosen region on 10-19 and 71-99, as on Italian DTT.

Pure Python, no Kodi imports.
"""

import io
import json
import os
import re
from urllib.parse import urlsplit

from .keys import id_key, name_key, words

# iptv-org category id -> Italian name (English names come from iptv-org itself)
CATEGORY_NAMES_IT = {
    "animation": "Animazione", "auto": "Motori", "business": "Economia", "classic": "Classici",
    "comedy": "Comedy", "cooking": "Cucina", "culture": "Cultura", "documentary": "Documentari",
    "education": "Educazione", "entertainment": "Intrattenimento", "family": "Famiglia",
    "general": "Generalisti", "interactive": "Interattivi", "kids": "Bambini",
    "legislative": "Istituzionali", "lifestyle": "Lifestyle", "movies": "Film", "music": "Musica",
    "news": "Notizie", "outdoor": "Natura e outdoor", "public": "Servizio pubblico",
    "relax": "Relax", "religious": "Religione", "series": "Serie TV", "science": "Scienza",
    "shop": "Televendite", "sports": "Sport", "travel": "Viaggi", "weather": "Meteo",
    "woman": "Donna", "xxx": "XXX",
}
FIRST_FREE_NUMBER = 100
_RESOLUTION_RE = re.compile(r"\((\d{3,4})p\)")


def category_id(name):
    """'Movies' -> 'movies' (iptv-org group-title back to its id)."""
    return re.sub(r"[^a-z]", "", (name or "").lower())


def category_name(cat_id_or_name, language="en"):
    """Display name of a category, None for 'undefined'."""
    cid = category_id(cat_id_or_name)
    if not cid or cid == "undefined":
        return None
    if language == "it" and cid in CATEGORY_NAMES_IT:
        return CATEGORY_NAMES_IT[cid]
    return cid.capitalize() if cat_id_or_name.islower() else cat_id_or_name


def channel_key(channel):
    """Same key for every stream of one channel (Canale5.it@SD / @HD -> canale5)."""
    return id_key(channel.tvg_id) if channel.tvg_id else name_key(channel.name)


_IP_HOST_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")


def _trust(channel):
    """(not a raw IP address, https): unofficial restreams on bare IPs come and go."""
    host = (urlsplit(channel.url).hostname or "").lower()
    return (not _IP_HOST_RE.match(host), channel.url.lower().startswith("https://"))


_PLAIN_FEEDS = ("", "sd", "hd", "fhd", "uhd", "4k")


def _plain_feed(channel):
    """False for alternative feeds that share a channel's id: Rai3.it@BISFJK,
    Rai3.it@FriuliVeneziaGiulia (regional news), DeAKids.it@Plus1 (time shift)."""
    feed = channel.tvg_id.split("@", 1)[1].lower() if "@" in channel.tvg_id else ""
    return feed in _PLAIN_FEEDS


def _quality(channel):
    match = _RESOLUTION_RE.search(channel.name)
    resolution = int(match.group(1)) if match else 0
    # 24/7 first, the plain channel before its regional/time-shifted feeds, then a real
    # host over a bare IP, https, not geo-blocked, then resolution
    return (not channel.not_247, _plain_feed(channel)) + _trust(channel) + (not channel.geo_blocked, resolution)


def dedupe(channels):
    """Keep one stream per channel: the best one (24/7 first, then resolution)."""
    best, order = {}, []
    for channel in channels:
        key = channel_key(channel)
        if key not in best:
            order.append(key)
            best[key] = channel
        elif _quality(channel) > _quality(best[key]):
            best[key] = channel
    return [best[k] for k in order]


class CountryTV(object):
    def __init__(self, data):
        self.country = data.get("country", "")
        self._lcn = dict((id_key(e["id"]), e["number"]) for e in data.get("lcn", []))
        self.local_numbers = list(data.get("local_numbers", []))
        self._not_local = set(id_key(i) for i in data.get("not_local", []))
        self._regions = data.get("regions", {})
        self._known = {}
        self._keywords = []
        for code, region in self._regions.items():
            for channel_id in region.get("channels", []):
                self._known[id_key(channel_id)] = code
            for keyword in region.get("keywords", []):
                self._keywords.append((words(keyword), code))
        # longest keyword first: "reggio calabria" wins over shorter ones
        self._keywords.sort(key=lambda kw: -len(kw[0]))

    @classmethod
    def load(cls, data_dir, country):
        if not data_dir or not country:
            return None
        path = os.path.join(data_dir, "tv", country.lower() + ".json")
        if not os.path.isfile(path):
            return None
        with io.open(path, "r", encoding="utf-8") as handle:
            return cls(json.load(handle))

    def regions(self):
        """[(code, name)] sorted by name."""
        return sorted(((c, r["name"]) for c, r in self._regions.items()), key=lambda r: r[1])

    def region_name(self, code):
        return (self._regions.get(code) or {}).get("name", "")

    def lcn(self, channel):
        return self._lcn.get(channel_key(channel))

    def region_of(self, channel):
        """Region code of a local channel, None for national/unknown ones."""
        key = channel_key(channel)
        if key in self._lcn or key in self._not_local:
            return None
        if key in self._known:
            return self._known[key]
        text = words(channel.name)
        for keyword, code in self._keywords:
            if keyword in text:
                return code
        return None

    def keep(self, channel, region, other_regions=False):
        """With a region chosen, drop the local channels of the other regions."""
        if not region or other_regions:
            return True
        return self.region_of(channel) in (None, region)


def assign_numbers(channels, tv=None, region=None):
    """{url: number}: LCN first, then the region's local numbers, then 100, 101..."""
    numbers, used = {}, set()
    if tv:
        for channel in channels:
            number = tv.lcn(channel)
            if number and number not in used:
                numbers[channel.url] = number
                used.add(number)
        if region:
            free_local = [n for n in tv.local_numbers if n not in used]
            for channel in channels:
                if not free_local:
                    break
                if channel.url not in numbers and tv.region_of(channel) == region:
                    numbers[channel.url] = free_local.pop(0)
                    used.add(numbers[channel.url])
    following = max([FIRST_FREE_NUMBER - 1] + list(used)) + 1
    for channel in channels:
        if channel.url not in numbers:
            numbers[channel.url] = following
            following += 1
    return numbers


def numbered(channels, tv=None, region=None):
    """[(number, channel)] sorted by number."""
    numbers = assign_numbers(channels, tv, region)
    return sorted(((numbers[c.url], c) for c in channels), key=lambda nc: nc[0])
