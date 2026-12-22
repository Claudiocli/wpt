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
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlsplit
from xml.sax.saxutils import quoteattr

from .catalog import filter_channels

from .keys import display_name, id_key, name_key  # noqa: F401  (re-exported)
from . import debuglog, m3u, onair
from .m3u import Channel, encode_headers
from .localtv import CountryTV, category_name, channel_key, dedupe, numbered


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

def adaptive_props(channel, kodi_major):
    """KODIPROP lines that make Kodi play HLS/DASH with InputStream Adaptive.

    Its live HLS handling is more robust than ffmpeg's, which sometimes stops
    the player on a live stream.
    """
    if any(key.startswith("inputstream") for key in channel.props):
        return {}  # the playlist already decides
    path = channel.url.lower().split("?")[0]
    if ".m3u8" in path:
        manifest = "hls"
    elif path.endswith(".mpd"):
        manifest = "mpd"
    else:
        return {}
    props = {"inputstream": "inputstream.adaptive"}
    if kodi_major < 21:
        props["inputstream.adaptive.manifest_type"] = manifest
    if channel.headers:
        headers = encode_headers(channel.headers)
        props["inputstream.adaptive.manifest_headers"] = headers
        props["inputstream.adaptive.stream_headers"] = headers
    return props


# Some HLS "master" playlists list many qualities (up to 1080p / 8 Mbps).
# Kodi's player (ffmpeg) analyses ALL of them before showing anything: on a
# Fire TV Stick that takes so long that the channel never opens, with no
# error. For these hosts the TV list points straight to one quality.
# Measured on Canale 5 (Mediaset's CDN): the 720p and 1080p qualities have no
# H.264 parameter sets in their segments ("non-existing PPS referenced, no
# frame") and never show a picture; 360p and 540p play fine. Hence the cap.
PIN_VARIANT_HOSTS = ("cdn-redge.media",)
PIN_MAX_BANDWIDTH = 3500000   # bits per second: up to 540p


def pick_variant(master_text, master_url, max_bandwidth=PIN_MAX_BANDWIDTH):
    """URL of the best variant not above max_bandwidth (the lowest if all are
    above it); None when the text is not a master playlist with 2+ variants."""
    variants, pending = [], None
    for line in master_text.splitlines():
        line = line.strip()
        if line.startswith("#EXT-X-STREAM-INF:"):
            match = re.search(r"BANDWIDTH=(\d+)", line)
            pending = int(match.group(1)) if match else 0
        elif line and not line.startswith("#") and pending is not None:
            variants.append((pending, urljoin(master_url, line)))
            pending = None
    if len(variants) < 2:
        return None
    fitting = [v for v in variants if v[0] <= max_bandwidth]
    return max(fitting)[1] if fitting else min(variants)[1]


def pin_variants(rows, epg_ids, fetcher):
    """Replace master playlists of PIN_VARIANT_HOSTS by one variant.

    Returns (rows, epg_ids, pinned). Anything that goes wrong keeps the
    original link, so a channel is never made worse.
    """
    new_rows, new_ids, pinned = [], dict(epg_ids), 0
    for number, channel, groups in rows:
        host = (urlsplit(channel.url).hostname or "").lower()
        if any(host.endswith(h) for h in PIN_VARIANT_HOSTS) and ".m3u8" in channel.url.lower():
            try:
                target = pick_variant(fetcher.get_text(channel.url), channel.url)
            except Exception:  # offline, blocked, odd content: keep the original
                target = None
            if target and target != channel.url:
                copy = Channel(channel.name, target, channel.logo, channel.group, channel.tvg_id,
                               channel.headers, channel.props)
                if channel.url in epg_ids:
                    new_ids[target] = epg_ids[channel.url]
                channel, pinned = copy, pinned + 1
        new_rows.append((number, channel, groups))
    return new_rows, new_ids, pinned


def build_m3u(rows, epg_ids, epg_url="", adaptive_kodi=None):
    """rows: list of (number, Channel, [groups]). epg_ids: {url: epg id}.
    adaptive_kodi: Kodi major version to use InputStream Adaptive, or None.

    IPTV Simple Client reads several groups separated by ';' and uses
    tvg-chno as the channel number.
    """
    header = "#EXTM3U"
    if epg_url:
        header += ' url-tvg=%s' % quoteattr(epg_url)
    lines = [header]
    for number, channel, groups in rows:
        name = display_name(channel.name).replace("\n", " ")
        attrs = [
            ("tvg-id", epg_ids.get(channel.url, channel.tvg_id)),
            ("tvg-name", name),
            ("tvg-logo", channel.logo),
            ("tvg-chno", str(number)),
            ("group-title", ";".join(g.replace(";", ",") for g in groups)),
        ]
        attr_text = " ".join("%s=%s" % (k, quoteattr(v)) for k, v in attrs if v)
        lines.append("#EXTINF:-1 %s,%s" % (attr_text, name))
        props = dict(channel.props)
        if adaptive_kodi:
            props.update(adaptive_props(channel, adaptive_kodi))
        for key, value in props.items():
            lines.append("#KODIPROP:%s=%s" % (key, value))
        lines.append(channel.kodi_url())
    return "\n".join(lines) + "\n"


def _has_content(path):
    try:
        return os.path.getsize(path) > 200
    except OSError:
        return False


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


class _Lineup(object):
    """Ordered channels, each with the list of groups it belongs to."""

    def __init__(self):
        self.channels = []
        self.groups = {}
        self._keys = {}

    def add(self, channel, group):
        key = channel_key(channel)
        if key in self._keys:  # same channel from another list: just add the group
            channel = self._keys[key]
        else:
            self._keys[key] = channel
            self.channels.append(channel)
            self.groups[channel.url] = []
        if group and group not in self.groups[channel.url]:
            self.groups[channel.url].append(group)


def export(catalog, fetcher, out_dir, countries, favourites=None, favourites_group="Favourites",
           epg_urls=(), filters=None, progress=None, data_dir=None, region=None,
           other_regions=False, genres=(), genre_languages=(), language="en", numbering=True,
           adaptive_kodi=None):
    """Create ``channels.m3u`` and ``guide.xml`` in ``out_dir``.

    countries: country codes; each becomes a group, its channels are also put
        in one group per category ("Film", "Religione"...).
    region: e.g. "IT-78"; its local channels get their own group and the local
        numbers, local channels of other regions are dropped unless other_regions.
    genres / genre_languages: extra lists per category from all countries,
        limited to the given languages (e.g. ["documentary"], ["ita"]).
    numbering: Italian DTT numbers (1 Rai 1 ... 5 Canale 5) when data exists.
    progress: optional callable(percent, message).
    """
    def report(percent, message):
        if progress:
            progress(percent, message)

    filters = filters or {}
    result = ExportResult()
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)

    names = dict((c["code"], c["name"]) for c in catalog.countries())
    lineup = _Lineup()
    number_data = None  # CountryTV used for the channel numbers

    for favourite in filter_channels(favourites or [], **filters):
        lineup.add(favourite, favourites_group)

    codes = [c.upper() for c in countries]
    steps = len(codes) + len(genres) or 1
    for index, code in enumerate(codes):
        report(5 + 40 * index // steps, names.get(code, code))
        try:
            channels = dedupe(filter_channels(catalog.channels("countries", code), **filters))
        except Exception as exc:
            result.errors.append("%s: %s" % (code, exc))
            continue
        tv = CountryTV.load(data_dir, code)
        country_region = region if tv and region and region.upper().startswith(code + "-") else None
        if tv and number_data is None:
            number_data = tv
        for channel in channels:
            if tv and not tv.keep(channel, country_region, other_regions):
                continue
            lineup.add(channel, names.get(code, code))
            if country_region and tv.region_of(channel) == country_region:
                lineup.add(channel, tv.region_name(country_region))
            for group in channel.groups:
                lineup.add(channel, category_name(group, language))

    # genre lists from all countries, in the chosen languages
    allowed_urls = None
    if genres and genre_languages:
        allowed_urls = set()
        for code in genre_languages:
            try:
                allowed_urls.update(c.url for c in catalog.channels("languages", code))
            except Exception as exc:
                result.errors.append("%s: %s" % (code, exc))
    for index, genre in enumerate(genres):
        report(5 + 40 * (len(codes) + index) // steps, genre)
        try:
            channels = filter_channels(catalog.channels("categories", genre), **filters)
        except Exception as exc:
            result.errors.append("%s: %s" % (genre, exc))
            continue
        for channel in dedupe(channels):
            if allowed_urls is None or channel.url in allowed_urls:
                lineup.add(channel, category_name(genre, language))

    result.channels = len(lineup.channels)
    rows = [(number, channel, lineup.groups[channel.url])
            for number, channel in numbered(lineup.channels, number_data if numbering else None,
                                            region if numbering else None)]

    m3u_path = os.path.join(out_dir, "channels.m3u")
    if not rows and _has_content(m3u_path):
        # Nothing could be downloaded (no internet, GitHub unreachable...): keep the
        # lists that worked instead of replacing them with empty ones.
        result.errors.append("no channels downloaded: the previous list was kept")
        _write_text(os.path.join(out_dir, "last_errors"), "\n".join(result.errors))
        report(100, "")
        return result

    # guide
    epg_ids, sources = {}, []
    for index, url in enumerate(epg_urls):
        report(50 + 30 * index // max(len(epg_urls), 1), url.rsplit("/", 1)[-1])
        try:
            path = fetcher.get_file(url)
            epg_ids = match_channels(lineup.channels, read_epg_channels(path), epg_ids)
            sources.append(path)
        except Exception as exc:
            result.errors.append("%s: %s" % (url, exc))

    report(85, "guide.xml")
    guide_path = os.path.join(out_dir, "guide.xml")
    if sources:
        result.programmes = write_filtered_epg(sources, set(epg_ids.values()), guide_path)
    elif _has_content(guide_path):
        result.errors.append("guide not downloaded: the previous guide was kept")
    else:
        _write_text(guide_path, '<?xml version="1.0" encoding="UTF-8"?>\n<tv></tv>\n')
    result.with_guide = len(epg_ids)

    report(95, "channels.m3u")
    debuglog.debug("export: %d channels before pinning, %d with guide id" % (len(rows), len(epg_ids)))
    rows, epg_ids, _pinned = pin_variants(rows, epg_ids, fetcher)
    debuglog.debug("export: variants pinned: %s" % (_pinned,))
    try:
        onair.write_index(os.path.join(out_dir, "onair.json"), onair.build_index(rows, epg_ids, guide_path))
    except Exception as exc:  # the "on air" screen is optional: never lose the channel list for it
        result.errors.append("on air: %s" % exc)
    _write_text(m3u_path, build_m3u(rows, epg_ids, adaptive_kodi=adaptive_kodi))
    _write_text(os.path.join(out_dir, "last_export"), str(int(time.time())))
    _write_text(os.path.join(out_dir, "last_errors"), "\n".join(result.errors))
    report(100, "")
    return result


def self_test(catalog, fetcher, country, filters=None, data_dir=None):
    """Run the steps of an export one by one for the diagnostics screen.

    Returns text lines: what each step gave, or the exception with the place in the
    code where it happened, so a problem on a device can be read from a photo.
    """
    import traceback
    lines = []

    def failed(step, exc):
        frame = traceback.extract_tb(exc.__traceback__)[-1]
        lines.append("%s: %s %s (%s:%d)" % (step, type(exc).__name__, str(exc)[:90],
                                            os.path.basename(frame.filename), frame.lineno))

    lines.append("base address: %s" % catalog.base_url)
    try:
        text = fetcher._download(catalog.playlist_url("countries", country))
    except Exception as exc:
        failed("download", exc)
        return lines
    count = text.count("#EXTINF")
    lines.append("download: %d bytes, %d channels in the text" % (len(text), count))
    if not count:
        lines.append("start of the answer: %r" % text[:70])
        return lines
    try:
        channels = m3u.parse_m3u(text)
        lines.append("parse: %d channels" % len(channels))
        channels = filter_channels(channels, **(filters or {}))
        lines.append("filters: %d channels" % len(channels))
        channels = dedupe(channels)
        lines.append("one stream per channel: %d" % len(channels))
        tv = CountryTV.load(data_dir, country) if data_dir else None
        lines.append("numbers/regions data: %s" % ("ok" if tv else "none"))
        rows = numbered(channels, tv, None)
        lines.append("numbered: %d" % len(list(rows)))
    except Exception as exc:
        failed("processing", exc)
    return lines


def last_errors(out_dir, limit=6):
    """Errors of the last export (one per line), for the diagnostics screen."""
    try:
        with io.open(os.path.join(out_dir, "last_errors"), "r", encoding="utf-8") as handle:
            return [line[:200] for line in handle.read().splitlines() if line.strip()][:limit]
    except (IOError, OSError):
        return []


def last_export_time(out_dir):
    try:
        with io.open(os.path.join(out_dir, "last_export"), "r", encoding="utf-8") as handle:
            return int(handle.read().strip())
    except (IOError, OSError, ValueError):
        return 0
