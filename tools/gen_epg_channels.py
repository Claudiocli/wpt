#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Build the channel list for our own TV guide (used by .github/workflows/epg.yml).

The guide is downloaded by the iptv-org/epg tool from Italian TV-listing
sites. Every channel of the iptv-org Italian playlist that one of those
sites knows is taken once, from the first site in SITES. The ids
(xmltv_id) are the same as the playlists' tvg-id, so World TV links the
guide to its channels exactly.

    python3 tools/gen_epg_channels.py --out build/it.channels.xml [--data DIR]

--data: folder with local copies (it.m3u and <site>.channels.xml), for
working offline; by default everything is downloaded from GitHub.
"""

import argparse
import os
import re
import sys
from urllib.request import urlopen
from xml.sax.saxutils import escape, quoteattr, unescape

STREAMS_URL = "https://raw.githubusercontent.com/iptv-org/iptv/master/streams/%s.m3u"
SITE_URL = "https://raw.githubusercontent.com/iptv-org/epg/master/sites/%s/%s.channels.xml"
# order = preference: official sites first
SITES = ["raiplay.it", "mediasetinfinity.mediaset.it", "superguidatv.it", "guidatv.sky.it"]
_CHANNEL_RE = re.compile(r"<channel\s+([^>]*)>([^<]*)</channel>")
_ATTR_RE = re.compile(r'(\w+)="([^"]*)"')


def read(path_or_url):
    if path_or_url.startswith("https://"):
        return urlopen(path_or_url, timeout=60).read().decode("utf-8")
    with open(path_or_url, encoding="utf-8") as handle:
        return handle.read()


def base_id(xmltv_id):
    return xmltv_id.split("@")[0].lower()


def playlist_ids(m3u_text):
    return set(base_id(i) for i in re.findall(r'tvg-id="([^"]+)"', m3u_text) if i)


def site_channels(xml_text):
    """[(attrs dict, display name)] of the channels that have an xmltv_id."""
    result = []
    for attrs_text, name in _CHANNEL_RE.findall(xml_text):
        # values are stored decoded and encoded again once by to_xml()
        attrs = dict((k, unescape(v, {"&quot;": '"'})) for k, v in _ATTR_RE.findall(attrs_text))
        if attrs.get("xmltv_id"):
            result.append((attrs, unescape(name)))
    return result


def select(wanted_ids, sites):
    """sites: [(site, channels)] in order of preference -> chosen channels."""
    chosen, taken = [], set()
    for site, channels in sites:
        for attrs, name in channels:
            key = base_id(attrs["xmltv_id"])
            if key in wanted_ids and key not in taken:
                taken.add(key)
                chosen.append((attrs, name))
    return chosen


def to_xml(channels):
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', "<channels>"]
    for attrs, name in channels:
        attr_text = " ".join("%s=%s" % (k, quoteattr(attrs[k]))
                             for k in ("site", "site_id", "lang", "xmltv_id") if k in attrs)
        lines.append("  <channel %s>%s</channel>" % (attr_text, escape(name)))
    lines.append("</channels>")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", required=True)
    parser.add_argument("--country", default="it")
    parser.add_argument("--data", help="folder with local copies instead of downloading")
    args = parser.parse_args(argv)

    def source(local_name, url):
        return os.path.join(args.data, local_name) if args.data else url

    wanted = playlist_ids(read(source(args.country + ".m3u", STREAMS_URL % args.country)))
    sites = [(s, site_channels(read(source(s + ".channels.xml", SITE_URL % (s, s))))) for s in SITES]
    chosen = select(wanted, sites)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(to_xml(chosen))
    per_site = dict((s, sum(1 for a, _ in chosen if a.get("site") == s)) for s in SITES)
    print("%d of %d channels have a guide source: %s" % (len(chosen), len(wanted), per_site))
    if not chosen:
        sys.exit("no channels selected")


if __name__ == "__main__":
    main()
