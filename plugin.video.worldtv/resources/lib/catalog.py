# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Channel catalogue based on the public iptv-org project.

iptv-org (https://github.com/iptv-org/iptv) collects links to TV channels
that are freely and publicly available on the Internet. The add-on does not
host any stream: it only reads the public playlists.
"""

import io
import json
import os
import re
import unicodedata

from .m3u import parse_m3u

DEFAULT_BASE_URL = "https://iptv-org.github.io"
FLAG_URL = "https://flagcdn.com/w320/%s.png"


def flag_url(country_code):
    code = (country_code or "").lower()
    if len(code) != 2 or not code.isalpha():
        return ""
    if code == "uk":
        code = "gb"
    return FLAG_URL % code


def normalize(text):
    """Lower-case and strip accents, for search and sorting."""
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def has_channels(text):
    """An empty answer or an error page is not a channel list."""
    return "#EXTINF" in text


class IptvOrg(object):
    def __init__(self, fetcher, base_url=DEFAULT_BASE_URL, data_dir=None):
        self.fetcher = fetcher
        self.base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self.failed_base_url = None  # a custom address that did not work (typo, dead mirror)
        self.data_dir = data_dir

    # -- URLs ----------------------------------------------------------------
    def api_url(self, name):
        return "%s/api/%s.json" % (self.base_url, name)

    def playlist_url(self, kind, code):
        """kind: 'countries', 'categories', 'languages', 'regions'."""
        return "%s/iptv/%s/%s.m3u" % (self.base_url, kind, code.lower())

    def index_url(self):
        return "%s/iptv/index.m3u" % self.base_url

    # -- helpers -------------------------------------------------------------
    def _text(self, path, validate=None):
        """Download base_url + path; if a custom address fails, use the standard one."""
        try:
            return self.fetcher.get_text(self.base_url + path, validate=validate)
        except Exception:
            if self.base_url == DEFAULT_BASE_URL:
                raise
            text = self.fetcher.get_text(DEFAULT_BASE_URL + path, validate=validate)
            self.failed_base_url, self.base_url = self.base_url, DEFAULT_BASE_URL
            return text

    def _api(self, name):
        return json.loads(self._text("/api/%s.json" % name))

    def _bundled(self, name):
        if not self.data_dir:
            return []
        path = os.path.join(self.data_dir, name + ".json")
        if not os.path.isfile(path):
            return []
        with io.open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)

    # -- lists -----------------------------------------------------------------
    def countries(self):
        """[{code, name, languages}] sorted by name. Falls back to bundled data."""
        try:
            raw = self._api("countries")
        except Exception:
            raw = self._bundled("countries")
        result = []
        for item in raw:
            code = item.get("code", "")
            if not code:
                continue
            result.append({
                "code": code.upper(),
                "name": item.get("name", code),
                "languages": item.get("languages", []),
            })
        result.sort(key=lambda c: normalize(c["name"]))
        return result

    def categories(self):
        try:
            raw = self._api("categories")
        except Exception:
            raw = self._bundled("categories")
        result = [{"id": c["id"], "name": c.get("name", c["id"])} for c in raw if c.get("id")]
        result.sort(key=lambda c: normalize(c["name"]))
        return result

    def languages(self):
        """Only languages actually spoken in some country (the full ISO 639-3
        list has thousands of entries that would have no channels)."""
        try:
            raw = self._api("languages")
        except Exception:
            raw = self._bundled("languages")
        used = set()
        for country in self.countries():
            used.update(country.get("languages") or [])
        result = []
        for lang in raw:
            code = lang.get("code")
            if code and (not used or code in used):
                result.append({"code": code, "name": lang.get("name", code)})
        result.sort(key=lambda l: normalize(l["name"]))
        return result

    def channels(self, kind, code):
        return parse_m3u(self._text("/iptv/%s/%s.m3u" % (kind, code.lower()), validate=has_channels))

    def all_channels(self):
        return parse_m3u(self._text("/iptv/index.m3u", validate=has_channels))


# Brands of pay-TV services: such channels are not legitimately free, so a
# free link to them is very likely pirated. Matched on the normalised name.
# "sky tg24" is excluded because it is a free channel in Italy.
PAID_PATTERNS = [
    r"\bsky\b(?!\s*tg\s*24)", r"\bdazn\b", r"\bbe\s?in\b", r"\bcanal\s?(\+|plus)",
    r"\bhbo\b", r"\bcinemax\b", r"\bshowtime\b", r"\bstarz\b", r"\bnetflix\b",
    r"\bprime\s?video\b", r"\bdisney\s?(\+|plus)", r"\bparamount\s?(\+|plus)",
    r"\beurosport\b", r"\bespn\b", r"\bfox\s?sports?\b", r"\bbt\s?sport\b",
    r"\btnt\s?sports?\b", r"\bmovistar\b", r"\bpremier\s?sports?\b", r"\bnba\s?tv\b",
    r"\bmediaset\s?premium\b", r"\binfinity\s?(\+|plus)", r"\bnow\s?tv\b",
    r"\bsportitalia\s?plus\b", r"\bppv\b", r"\bpay\s?per\s?view\b",
]
ADULT_PATTERNS = [r"\bxxx\b", r"\badult", r"\bporn", r"\berotic", r"\bplayboy\b", r"\bhustler\b",
                  r"\bbrazzers\b", r"\bred\s?light\b", r"\b18\s?\+"]
_PAID_RE = re.compile("|".join(PAID_PATTERNS))
_ADULT_RE = re.compile("|".join(ADULT_PATTERNS))


def looks_paid(channel):
    return bool(_PAID_RE.search(normalize(channel.name)))


def looks_adult(channel):
    return bool(_ADULT_RE.search(normalize(channel.name + " " + channel.group)))


def filter_channels(channels, hide_not_247=False, hide_geo_blocked=False,
                    hide_paid=True, hide_adult=True):
    result = []
    for channel in channels:
        if hide_not_247 and channel.not_247:
            continue
        if hide_geo_blocked and channel.geo_blocked:
            continue
        if hide_paid and looks_paid(channel):
            continue
        if hide_adult and looks_adult(channel):
            continue
        result.append(channel)
    return result


def search_channels(channels, query):
    """All words of the query must appear in the name or group."""
    words = normalize(query).split()
    if not words:
        return []
    seen = set()
    result = []
    for channel in channels:
        haystack = normalize(channel.name + " " + channel.group)
        if all(w in haystack for w in words) and channel.url not in seen:
            seen.add(channel.url)
            result.append(channel)
    return result


def group_names(channels):
    """Distinct group names (iptv-org categories), sorted."""
    names = set()
    for channel in channels:
        names.update(channel.groups or [""])
    return sorted(names, key=normalize)


def channels_in_group(channels, group):
    return [c for c in channels if group in (c.groups or [""])]
