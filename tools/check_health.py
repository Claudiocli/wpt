#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Daily health check of World TV (run by .github/workflows/health.yml).

    python3 tools/check_health.py [--decode] [--report report.md] [--json out.json]

Three checks:
  1. the Italian national channels (the ones with a TV number, 1-64): the
     link the add-on would choose must answer, list segments and, with
     --decode, really give pictures when ffmpeg plays it for a few seconds;
  2. the TV guide published on the "epg" branch: enough programmes, and
     programmes for at least the next 24 hours;
  3. the Kodi repository: addons.xml, the add-on ZIP and its SHA-256 match,
     and the published version is the one in the code.

A channel that answers 403/451 from the check server is reported as
"blocked" (probably geo-blocked: the server is not in Italy) and is not
counted as broken. Exit code 1 when something that matters is broken.
"""

import argparse
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.request import Request, urlopen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "plugin.video.worldtv"))
from resources.lib import catalog, livetv, localtv, m3u  # noqa: E402

OWNER_REPO = "Claudiocli/wpt"
RAW = "https://raw.githubusercontent.com/%s/refs/heads/" % OWNER_REPO
LIST_URL = "https://raw.githubusercontent.com/iptv-org/iptv/gh-pages/countries/it.m3u"
GUIDE_URL = RAW + "epg/guide.xml.gz"
REPO_URL = RAW + "claude/kodi-world-tv-plugin-qbx91s/repo/"
DATA_DIR = os.path.join(ROOT, "plugin.video.worldtv", "resources", "data")
USER_AGENT = "Mozilla/5.0 (WorldTV health check)"

CRITICAL = (1, 2, 3, 4, 5, 6, 7, 9)      # Rai 1-3, Rete 4, Canale 5, Italia 1, La7, Nove
KNOWN_BAD = {8: "TV8 has no official free stream (only an unofficial raw-IP restream)"}
MAX_BROKEN_SHARE = 0.4
MIN_GUIDE_PROGRAMMES = 1000
MIN_GUIDE_HOURS = 24

OK, BLOCKED, BROKEN = "ok", "blocked", "broken"


class Blocked(Exception):
    """The server refused us (403/451): probably a geo-block."""


def fetch(url, limit=None, timeout=20):
    request = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.read(limit) if limit else response.read()
    except HTTPError as exc:
        if exc.code in (401, 403, 451):
            raise Blocked("HTTP %d" % exc.code)
        raise


def fetch_text(url, timeout=20):
    return fetch(url, timeout=timeout).decode("utf-8", "replace")


# -- channels ------------------------------------------------------------------------

def national_channels(list_text, data_dir=DATA_DIR):
    """[(number, Channel)] the add-on would put on its national numbers (1-64)."""
    tv = localtv.CountryTV.load(data_dir, "IT")
    chosen = localtv.dedupe(catalog.filter_channels(m3u.parse_m3u(list_text)))
    result = []
    for channel in chosen:
        number = tv.lcn(channel)
        if number:
            result.append((number, channel))
    return sorted(result, key=lambda item: item[0])


def stream_url(channel, get_text=fetch_text):
    """The link IPTV Simple will get: same one-quality rule as the export."""
    url = channel.url
    host = livetv.urlsplit(url).hostname or ""
    if any(host.endswith(h) for h in livetv.PIN_VARIANT_HOSTS):
        try:
            return livetv.pick_variant(get_text(url), url) or url
        except Exception:
            return url
    return url


def check_stream(url, get_text=fetch_text, get_bytes=fetch):
    """(state, detail) from the playlists and one segment."""
    try:
        text = get_text(url)
        if not text.lstrip().startswith("#EXTM3U"):
            return BROKEN, "not an HLS playlist"
        base = url
        if "#EXT-X-STREAM-INF" in text:
            variants = [l.strip() for l in text.splitlines() if l.strip() and not l.startswith("#")]
            base = urljoin(url, variants[0])
            text = get_text(base)
        segments = [l.strip() for l in text.splitlines() if l.strip() and not l.startswith("#")]
        if not segments:
            return BROKEN, "no segments in the playlist"
        data = get_bytes(urljoin(base, segments[-1]), limit=65536)
        if not data:
            return BROKEN, "empty segment"
        return OK, "%d segments" % len(segments)
    except Blocked as exc:
        return BLOCKED, str(exc)
    except Exception as exc:
        return BROKEN, "%s: %s" % (type(exc).__name__, str(exc)[:80])


def decode_frames(url, seconds=5, timeout=40):
    """Number of video frames ffmpeg decodes in a few seconds (None: no ffmpeg)."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None
    try:
        run = subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-stats", "-user_agent", USER_AGENT,
                              "-t", str(seconds), "-i", url, "-an", "-f", "null", "-"],
                             capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 0
    frames = re.findall(r"frame=\s*(\d+)", run.stderr.decode("utf-8", "replace"))
    return int(frames[-1]) if frames else 0


def check_channels(list_text, decode=False):
    rows = []

    def one(item):
        number, channel = item
        url = stream_url(channel)
        state, detail = check_stream(url)
        if state == OK and decode:
            frames = decode_frames(url)
            if frames is not None and frames < 25:
                state, detail = BROKEN, "no picture (%d frames in 5 s)" % frames
            elif frames:
                detail += ", picture ok"
        return {"number": number, "name": livetv.display_name(channel.name), "state": state, "detail": detail,
                "host": livetv.urlsplit(url).hostname or ""}

    with ThreadPoolExecutor(6) as pool:
        rows = list(pool.map(one, national_channels(list_text)))
    return rows


# -- guide ---------------------------------------------------------------------------

def guide_report(xml_bytes, now=None):
    """(channels with programmes, programmes, hours of guide still ahead)."""
    now = now or time.time()
    root = ET.fromstring(xml_bytes)
    channels, count, last_stop = set(), 0, 0
    for programme in root.iter("programme"):
        count += 1
        channels.add(programme.get("channel"))
        stop = programme.get("stop") or ""
        try:
            stamp = time.mktime(time.strptime(stop[:14], "%Y%m%d%H%M%S")) - time.timezone
        except ValueError:
            continue
        last_stop = max(last_stop, stamp)
    ahead = max(0.0, (last_stop - now) / 3600.0) if last_stop else 0.0
    return len(channels), count, ahead


def check_guide(url=GUIDE_URL):
    try:
        data = gzip.decompress(fetch(url, timeout=60))
        filled, programmes, hours = guide_report(data)
    except Exception as exc:
        return BROKEN, "guide not readable: %s: %s" % (type(exc).__name__, str(exc)[:80])
    detail = "%d channels, %d programmes, %.0f h ahead" % (filled, programmes, hours)
    if programmes < MIN_GUIDE_PROGRAMMES or hours < MIN_GUIDE_HOURS:
        return BROKEN, detail
    return OK, detail


# -- repository ----------------------------------------------------------------------

def local_version(addon_xml_path):
    return ET.parse(addon_xml_path).getroot().get("version")


def check_repository(base=REPO_URL, local_addon=None):
    problems, notes = [], []
    try:
        root = ET.fromstring(fetch(base + "addons.xml"))
        published = dict((a.get("id"), a.get("version")) for a in root.iter("addon"))
        md5 = fetch_text(base + "addons.xml.md5").strip()
        if hashlib.md5(fetch(base + "addons.xml")).hexdigest() != md5:
            problems.append("addons.xml.md5 does not match")
        for addon_id, version in sorted(published.items()):
            if addon_id.startswith("repository."):
                continue
            zip_name = "%s/%s-%s.zip" % (addon_id, addon_id, version)
            digest = hashlib.sha256(fetch(base + zip_name, timeout=60)).hexdigest()
            expected = fetch_text(base + zip_name + ".sha256").split()[0]
            if digest != expected:
                problems.append("%s: SHA-256 of the ZIP does not match" % zip_name)
            notes.append("%s %s" % (addon_id, version))
        if local_addon and published.get("plugin.video.worldtv") != local_version(local_addon):
            problems.append("published version %s is not the code's %s (run tools/build_repo.py and push)" % (
                published.get("plugin.video.worldtv"), local_version(local_addon)))
    except Exception as exc:
        problems.append("%s: %s" % (type(exc).__name__, str(exc)[:100]))
    if problems:
        return BROKEN, "; ".join(problems)
    return OK, ", ".join(notes)


# -- verdict and report --------------------------------------------------------------

def verdict(channel_rows, guide, repo):
    """List of reasons why the check fails (empty: all fine)."""
    reasons = []
    for row in channel_rows:
        if row["number"] in CRITICAL and row["state"] == BROKEN:
            reasons.append("%d %s does not work (%s)" % (row["number"], row["name"], row["detail"]))
    counted = [r for r in channel_rows if r["number"] not in KNOWN_BAD and r["state"] != BLOCKED]
    broken = [r for r in counted if r["state"] == BROKEN]
    if counted and len(broken) / float(len(counted)) > MAX_BROKEN_SHARE:
        reasons.append("%d of %d national channels are broken" % (len(broken), len(counted)))
    if guide[0] != OK:
        reasons.append("TV guide: " + guide[1])
    if repo[0] != OK:
        reasons.append("Repository: " + repo[1])
    return reasons


def render(channel_rows, guide, repo, reasons):
    icon = {OK: "✅", BLOCKED: "🌍", BROKEN: "❌"}
    lines = ["# World TV daily check", ""]
    lines.append("**%s**" % ("All fine ✅" if not reasons else "Problems found ❌"))
    lines.extend("- " + r for r in reasons)
    lines += ["", "## Kodi repository", "%s %s" % (icon[repo[0]], repo[1]), "",
              "## TV guide", "%s %s" % (icon[guide[0]], guide[1]), "",
              "## National channels", "", "| N | Channel | State | Detail |", "|--:|---|---|---|"]
    for row in channel_rows:
        detail = row["detail"] + (" — " + KNOWN_BAD[row["number"]] if row["number"] in KNOWN_BAD else "")
        lines.append("| %d | %s | %s | %s |" % (row["number"], row["name"], icon[row["state"]], detail))
    lines += ["", "🌍 = the check server (outside Italy) was refused: probably geo-blocked, not counted as broken."]
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--decode", action="store_true", help="also play each channel with ffmpeg for 5 seconds")
    parser.add_argument("--report", help="write the Markdown report here")
    parser.add_argument("--json", help="write the results here")
    args = parser.parse_args(argv)

    rows = check_channels(fetch_text(LIST_URL), decode=args.decode)
    guide = check_guide()
    repo = check_repository(local_addon=os.path.join(ROOT, "plugin.video.worldtv", "addon.xml"))
    reasons = verdict(rows, guide, repo)
    report = render(rows, guide, repo, reasons)
    print(report)
    if args.report:
        with open(args.report, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(report)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as handle:
            json.dump({"ok": not reasons, "reasons": reasons, "channels": rows}, handle, indent=1)
    sys.exit(1 if reasons else 0)


if __name__ == "__main__":
    main()
