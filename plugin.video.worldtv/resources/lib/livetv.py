# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Live TV export for Kodi's "TV" section (via IPTV Simple Client).

Writes two local files:
    channels.m3u  the channels of the chosen countries (+ favourites)
    guide.xml     an XMLTV guide, filtered to those channels

Guide sources (XMLTV, plain or .gz) use their own channel ids, which rarely
match the playlists' ``tvg-id``. Channels are therefore matched by id first
and then by a normalised name ("Rai 1 HD (1080p)" -> "rai1"), and the M3U is
written with the guide's ids so that IPTV Simple can link them.

Pure Python, no Kodi imports.
"""

import gzip
import io
import os
import re
import time
import unicodedata
import xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr

from .catalog import filter_channels

_BRACKETS_RE = re.compile(r"\([^)]*\)|\[[^\]]*\]")
_QUALITY_RE = re.compile(r"\b(?:hd|fhd|uhd|sd|4k|hevc|h265|1080p|720p|576p|480p|360p)\b")
_COUNTRY_SUFFIX_RE = re.compile(r"\.[a-z]{2}$")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def name_key(text):
    """'Rai 1 HD (1080p) [Geo-blocked]' -> 'rai1'."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    text = _BRACKETS_RE.sub(" ", text)
    text = text.replace("&", "and").replace("+", "plus")
    text = _QUALITY_RE.sub(" ", text)
    return _NON_ALNUM_RE.sub("", text)


def id_key(tvg_id):
    """'Rai1.it@SD' -> 'rai1', 'Rai.1.it' -> 'rai1'."""
    tvg_id = (tvg_id or "").split("@")[0].lower()
    tvg_id = _COUNTRY_SUFFIX_RE.sub("", tvg_id)
    return _NON_ALNUM_RE.sub("", tvg_id)


# -- XMLTV reading ----------------------------------------------------------------

def _has_inline_dtd(head):
    """True for '<!ENTITY ...>' or '<!DOCTYPE tv [ ... ]>' (an internal subset)."""
    upper = head.upper()
    if b"<!ENTITY" in upper:
        return True
    start = upper.find(b"<!DOCTYPE")
    if start < 0:
        return False
    declaration = upper[start:upper.find(b">", start) + 1 or len(upper)]
    return b"[" in declaration


def _open_xml(path):
    with open(path, "rb") as handle:
        magic = handle.read(2)
    opener = gzip.open if magic == b"\x1f\x8b" else open
    # XMLTV guides never need entities: refusing them blocks "billion laughs"
    # style files that would exhaust the memory while parsing.
    with opener(path, "rb") as handle:
        head = handle.read(64 * 1024)
    if _has_inline_dtd(head):
        raise ValueError("Unsafe XML (entities) in %s" % path)
    return opener(path, "rb")


def read_epg_channels(path):
    """{epg_id: [display names]} without loading the programmes in memory."""
    channels = {}
    with _open_xml(path) as handle:
        for _, elem in ET.iterparse(handle, events=("end",)):
            if elem.tag == "channel":
                names = [n.text.strip() for n in elem.findall("display-name") if n.text]
                channels[elem.get("id", "")] = names
                elem.clear()
            elif elem.tag == "programme":
                break  # XMLTV lists all channels before the programmes
    channels.pop("", None)
    return channels


def match_channels(channels, epg_channels, taken=None):
    """Return {channel.url: epg_id}. ``taken`` maps already matched urls."""
    exact = dict((cid.lower(), cid) for cid in epg_channels)
    by_id, by_name = {}, {}
    for cid, names in epg_channels.items():
        by_id.setdefault(id_key(cid), cid)
        for name in names:
            by_name.setdefault(name_key(name), cid)

    result = dict(taken or {})
    for channel in channels:
        if channel.url in result:
            continue
        tvg = channel.tvg_id.lower()
        candidates = [
            exact.get(tvg) if tvg else None,
            exact.get(tvg.split("@")[0]) if tvg else None,
            by_id.get(id_key(channel.tvg_id)) if channel.tvg_id else None,
            by_name.get(name_key(channel.name)),
            by_id.get(name_key(channel.name)),
        ]
        for candidate in candidates:
            if candidate:
                result[channel.url] = candidate
                break
    return result


def write_filtered_epg(sources, wanted_ids, out_path):
    """Merge XMLTV ``sources`` keeping only ``wanted_ids``. Returns #programmes.

    An id found in an earlier source is not taken again from a later one.
    """
    tmp = out_path + ".tmp"
    written_channels = set()
    programmes = 0
    with io.open(tmp, "w", encoding="utf-8") as out:
        out.write('<?xml version="1.0" encoding="UTF-8"?>\n<tv generator-info-name="plugin.video.worldtv">\n')
        for path in sources:
            this_source = set()
            with _open_xml(path) as handle:
                for _, elem in ET.iterparse(handle, events=("end",)):
                    if elem.tag == "channel":
                        cid = elem.get("id", "")
                        if cid in wanted_ids and cid not in written_channels:
                            elem.tail = None
                            out.write(ET.tostring(elem, encoding="unicode") + "\n")
                            written_channels.add(cid)
                            this_source.add(cid)
                        elem.clear()
                    elif elem.tag == "programme":
                        if elem.get("channel") in this_source:
                            elem.tail = None
                            out.write(ET.tostring(elem, encoding="unicode") + "\n")
                            programmes += 1
                        elem.clear()
        out.write("</tv>\n")
    os.replace(tmp, out_path)
    return programmes


# -- M3U writing -------------------------------------------------------------------

def build_m3u(entries, epg_ids, epg_url=""):
    """entries: list of (Channel, group). epg_ids: {url: epg id}."""
    header = "#EXTM3U"
    if epg_url:
        header += ' url-tvg=%s' % quoteattr(epg_url)
    lines = [header]
    for number, (channel, group) in enumerate(entries, 1):
        attrs = [
            ("tvg-id", epg_ids.get(channel.url, channel.tvg_id)),
            ("tvg-name", channel.name),
            ("tvg-logo", channel.logo),
            ("tvg-chno", str(number)),
            ("group-title", group),
        ]
        attr_text = " ".join("%s=%s" % (k, quoteattr(v)) for k, v in attrs if v)
        lines.append("#EXTINF:-1 %s,%s" % (attr_text, channel.name.replace("\n", " ")))
        for key, value in channel.props.items():
            lines.append("#KODIPROP:%s=%s" % (key, value))
        lines.append(channel.kodi_url())
    return "\n".join(lines) + "\n"


def _write_text(path, text):
    tmp = path + ".tmp"
    with io.open(tmp, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.replace(tmp, path)


# -- export --------------------------------------------------------------------------

def parse_list(text):
    """'IT, fr  de' -> ['IT', 'FR', 'DE'] ; works for URLs too (no upper)."""
    return [p for p in re.split(r"[\s,;]+", text or "") if p]


class ExportResult(object):
    def __init__(self):
        self.channels = 0
        self.with_guide = 0
        self.programmes = 0
        self.errors = []

    def __repr__(self):
        return "ExportResult(channels=%d, with_guide=%d, programmes=%d, errors=%r)" % (
            self.channels, self.with_guide, self.programmes, self.errors)


def export(catalog, fetcher, out_dir, countries, favourites=None, favourites_group="Favourites",
           epg_urls=(), filters=None, progress=None):
    """Create ``channels.m3u`` and ``guide.xml`` in ``out_dir``.

    countries: list of country codes; favourites: list of Channel.
    progress: optional callable(percent, message).
    """
    def report(percent, message):
        if progress:
            progress(percent, message)

    result = ExportResult()
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)

    names = dict((c["code"], c["name"]) for c in catalog.countries())
    entries, seen = [], set()

    def add(channels, group):
        for channel in filter_channels(channels, **(filters or {})):
            if channel.url not in seen:
                seen.add(channel.url)
                entries.append((channel, group))

    if favourites:
        add(favourites, favourites_group)
    codes = [c.upper() for c in countries]
    for index, code in enumerate(codes):
        report(5 + 35 * index // max(len(codes), 1), names.get(code, code))
        try:
            add(catalog.channels("countries", code), names.get(code, code))
        except Exception as exc:
            result.errors.append("%s: %s" % (code, exc))
    result.channels = len(entries)

    # guide
    epg_ids, sources = {}, []
    channels_only = [c for c, _ in entries]
    for index, url in enumerate(epg_urls):
        report(45 + 35 * index // max(len(epg_urls), 1), url.rsplit("/", 1)[-1])
        try:
            path = fetcher.get_file(url)
            epg_ids = match_channels(channels_only, read_epg_channels(path), epg_ids)
            sources.append(path)
        except Exception as exc:
            result.errors.append("%s: %s" % (url, exc))

    report(85, "guide.xml")
    guide_path = os.path.join(out_dir, "guide.xml")
    if sources:
        result.programmes = write_filtered_epg(sources, set(epg_ids.values()), guide_path)
    else:
        _write_text(guide_path, '<?xml version="1.0" encoding="UTF-8"?>\n<tv></tv>\n')
    result.with_guide = len(epg_ids)

    _write_text(os.path.join(out_dir, "channels.m3u"), build_m3u(entries, epg_ids))
    _write_text(os.path.join(out_dir, "last_export"), str(int(time.time())))
    report(100, "")
    return result


def last_export_time(out_dir):
    try:
        with io.open(os.path.join(out_dir, "last_export"), "r", encoding="utf-8") as handle:
            return int(handle.read().strip())
    except (IOError, OSError, ValueError):
        return 0
