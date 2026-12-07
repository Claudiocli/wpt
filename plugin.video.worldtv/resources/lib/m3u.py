# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""M3U / M3U8 playlist parser.

Pure Python, no Kodi dependencies, so it can be unit-tested anywhere.

Supported tags:
    #EXTINF      channel title and attributes (tvg-id, tvg-logo, group-title...)
    #EXTVLCOPT   http-user-agent / http-referrer / http-origin
    #KODIPROP    passed to the Kodi ListItem as properties
    #EXTGRP      group fallback
Kodi-style headers appended to the URL (``url|User-Agent=x&Referer=y``) are
also understood.
"""

import re
from urllib.parse import parse_qsl, quote

_ATTR_RE = re.compile(r'([A-Za-z0-9_-]+)="([^"]*)"')
_NOT_247_RE = re.compile(r"\[\s*not\s*24/7\s*\]", re.IGNORECASE)
_GEO_RE = re.compile(r"\[\s*geo-?blocked\s*\]", re.IGNORECASE)

_VLC_HEADER_MAP = {
    "http-user-agent": "User-Agent",
    "http-referrer": "Referer",
    "http-referer": "Referer",
    "http-origin": "Origin",
}


class Channel(object):
    """A single playable channel."""

    __slots__ = ("name", "url", "logo", "group", "tvg_id", "headers", "props")

    def __init__(self, name, url, logo="", group="", tvg_id="", headers=None, props=None):
        self.name = name
        self.url = url
        self.logo = logo
        self.group = group
        self.tvg_id = tvg_id
        self.headers = dict(headers or {})
        self.props = dict(props or {})

    # -- flags used by iptv-org in channel titles -------------------------
    @property
    def not_247(self):
        return bool(_NOT_247_RE.search(self.name))

    @property
    def geo_blocked(self):
        return bool(_GEO_RE.search(self.name))

    @property
    def groups(self):
        """iptv-org uses ';' to put a channel in several categories."""
        return [g.strip() for g in self.group.split(";") if g.strip()]

    # -- serialisation -----------------------------------------------------
    def to_dict(self):
        data = {"name": self.name, "url": self.url}
        for key in ("logo", "group", "tvg_id"):
            value = getattr(self, key)
            if value:
                data[key] = value
        if self.headers:
            data["headers"] = self.headers
        if self.props:
            data["props"] = self.props
        return data

    @classmethod
    def from_dict(cls, data):
        return cls(
            name=data.get("name", ""),
            url=data.get("url", ""),
            logo=data.get("logo", ""),
            group=data.get("group", ""),
            tvg_id=data.get("tvg_id", ""),
            headers=data.get("headers"),
            props=data.get("props"),
        )

    def kodi_url(self):
        """URL with headers in Kodi's ``url|Header=value&...`` syntax."""
        if not self.headers:
            return self.url
        return self.url + "|" + encode_headers(self.headers)

    def __eq__(self, other):
        return isinstance(other, Channel) and self.to_dict() == other.to_dict()

    def __repr__(self):
        return "Channel(%r, %r)" % (self.name, self.url)


def encode_headers(headers):
    return "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in headers.items())


def _split_extinf(line):
    """Split '#EXTINF:-1 attr="a,b",Title' into (attributes part, title).

    The separator is the first comma that is *not* inside double quotes.
    """
    body = line[len("#EXTINF:"):]
    in_quotes = False
    for i, char in enumerate(body):
        if char == '"':
            in_quotes = not in_quotes
        elif char == "," and not in_quotes:
            return body[:i], body[i + 1:].strip()
    return body, ""


def _split_url_headers(url):
    if "|" not in url:
        return url, {}
    url, _, raw = url.partition("|")
    return url.strip(), dict(parse_qsl(raw, keep_blank_values=True))


def parse_m3u(text):
    """Parse playlist text and return a list of :class:`Channel`."""
    if text.startswith("﻿"):
        text = text[1:]

    channels = []
    info = None
    headers = {}
    props = {}
    group_fallback = ""

    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.upper().startswith("#EXTM3U"):
            continue

        upper = line.upper()
        if upper.startswith("#EXTINF:"):
            attrs_part, title = _split_extinf(line)
            attrs = dict((k.lower(), v) for k, v in _ATTR_RE.findall(attrs_part))
            info = {"title": title or attrs.get("tvg-name", ""), "attrs": attrs}
            headers, props, group_fallback = {}, {}, ""
            if attrs.get("user-agent"):
                headers["User-Agent"] = attrs["user-agent"]
            if attrs.get("http-referrer") or attrs.get("referer"):
                headers["Referer"] = attrs.get("http-referrer") or attrs.get("referer")
        elif upper.startswith("#EXTVLCOPT:"):
            key, _, value = line[len("#EXTVLCOPT:"):].partition("=")
            header = _VLC_HEADER_MAP.get(key.strip().lower())
            if header and value.strip():
                headers[header] = value.strip()
        elif upper.startswith("#KODIPROP:"):
            key, _, value = line[len("#KODIPROP:"):].partition("=")
            if key.strip():
                props[key.strip()] = value.strip()
        elif upper.startswith("#EXTGRP:"):
            group_fallback = line[len("#EXTGRP:"):].strip()
        elif line.startswith("#"):
            continue
        else:
            url, url_headers = _split_url_headers(line)
            merged = dict(headers)
            merged.update(url_headers)
            attrs = info["attrs"] if info else {}
            name = (info["title"] if info else "") or url
            channels.append(Channel(
                name=name,
                url=url,
                logo=attrs.get("tvg-logo", ""),
                group=attrs.get("group-title", "") or group_fallback,
                tvg_id=attrs.get("tvg-id", ""),
                headers=merged,
                props=props,
            ))
            info, headers, props, group_fallback = None, {}, {}, ""

    return channels
