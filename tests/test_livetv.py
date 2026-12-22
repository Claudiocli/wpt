import gzip
import os

import xbmc
import xbmcaddon
import xbmcgui
from conftest import SAMPLE_M3U
from resources.lib import livetv
from resources.lib.catalog import IptvOrg
from resources.lib.m3u import Channel, parse_m3u
from test_catalog import FakeFetcher
from test_plugin import PAGES, run  # noqa: F401  (also activates the kodi fixture)
from test_plugin import kodi  # noqa: F401

GUIDE = """<?xml version="1.0" encoding="UTF-8"?>
<tv>
  <channel id="Rai.1.it"><display-name>Rai 1</display-name></channel>
  <channel id="RaiNews24.it"><display-name>Rai News 24</display-name></channel>
  <channel id="Other.it"><display-name>Other</display-name></channel>
  <programme start="20261207200000 +0100" stop="20261207210000 +0100" channel="Rai.1.it">
    <title lang="it">Telegiornale &amp; meteo</title></programme>
  <programme start="20261207200000 +0100" stop="20261207210000 +0100" channel="RaiNews24.it">
    <title>News</title></programme>
  <programme start="20261207200000 +0100" stop="20261207210000 +0100" channel="Other.it">
    <title>Skip me</title></programme>
</tv>
"""


def test_keys():
    assert livetv.name_key("Rai 1 HD (1080p) [Geo-blocked]") == "rai1"
    assert livetv.name_key("Canale 5 FHD") == "canale5"
    assert livetv.id_key("Rai1.it@SD") == "rai1"
    assert livetv.id_key("Rai.1.it") == "rai1"
    assert livetv.parse_list(" it, fr;de\n") == ["it", "fr", "de"]


def test_match_channels():
    chans = parse_m3u(SAMPLE_M3U)
    epg = {"Rai.1.it": ["Rai 1"], "RaiNews24.it": ["Rai News 24"]}
    matched = livetv.match_channels(chans, epg)
    assert matched == {chans[0].url: "Rai.1.it", chans[1].url: "RaiNews24.it"}


def test_build_m3u_roundtrip():
    ch = Channel('A "quoted" & ch', "http://x/1.m3u8", logo="http://l", tvg_id="A.it",
                 headers={"Referer": "http://r/"}, props={"inputstream": "inputstream.adaptive"})
    text = livetv.build_m3u([(7, ch, ["Italy", "Film"])], {"http://x/1.m3u8": "Epg.A"})
    back = parse_m3u(text)[0]
    assert back.tvg_id == "Epg.A" and back.groups == ["Italy", "Film"] and back.name == ch.name
    assert livetv.display_name("Rai 1 (1080p) [Geo-blocked]") == "Rai 1"
    assert back.headers == {"Referer": "http://r/"} and back.props == ch.props
    assert 'tvg-chno="7"' in text


def test_export_with_gzip_guide(tmp_path):
    guide = tmp_path / "guide.xml.gz"
    guide.write_bytes(gzip.compress(GUIDE.encode("utf-8")))

    class Fetcher(FakeFetcher):
        def get_file(self, url, ttl=None):
            return str(guide)

    fetcher = Fetcher({"https://iptv-org.github.io/iptv/countries/it.m3u": SAMPLE_M3U})
    catalog = IptvOrg(fetcher, data_dir=os.path.join(os.path.dirname(livetv.__file__), "..", "data"))
    fav = Channel("My fav", "http://fav/1")
    out = tmp_path / "tv"
    res = livetv.export(catalog, fetcher, str(out), ["it", "zz"], favourites=[fav],
                        epg_urls=["https://epg.example/it.xml.gz"],
                        data_dir=os.path.join(os.path.dirname(livetv.__file__), "..", "data"))
    assert res.channels == 6 and res.with_guide == 2 and res.programmes == 2
    assert len(res.errors) == 1  # country "ZZ" does not exist

    text = (out / "channels.m3u").read_text(encoding="utf-8")
    m3u = parse_m3u(text)
    assert m3u[0].tvg_id == "Rai.1.it" and m3u[0].groups == ["Italy", "General"]
    assert 'tvg-chno="1"' in text.split("\n")[1]  # Rai 1 is number 1
    fav = [c for c in m3u if c.name == "My fav"][0]
    assert fav.groups == ["Favourites"]

    from resources.lib import onair
    index = onair.load_index(str(out / "onair.json"))
    assert [c["number"] for c in index["channels"]][0] == 1 and len(index["channels"]) == 6

    xml = (out / "guide.xml").read_text(encoding="utf-8")
    assert "Skip me" not in xml and "Other.it" not in xml
    assert "Telegiornale &amp; meteo" in xml
    assert livetv.last_export_time(str(out)) > 0


def test_export_without_guide(tmp_path):
    fetcher = FakeFetcher({"https://iptv-org.github.io/iptv/countries/it.m3u": SAMPLE_M3U})
    res = livetv.export(IptvOrg(fetcher), fetcher, str(tmp_path), ["IT"], filters={"hide_geo_blocked": True})
    assert res.channels == 4 and res.with_guide == 0
    assert "<tv>" in (tmp_path / "guide.xml").read_text(encoding="utf-8")


def _tv_setup_env(monkeypatch):
    from resources.lib.fetcher import Fetcher

    def fake_bytes(self, url):
        if url.endswith(".xml.gz"):
            return gzip.compress(GUIDE.encode("utf-8"))
        raise IOError("404")
    monkeypatch.setattr(Fetcher, "_download_bytes", fake_bytes)
    monkeypatch.setattr(xbmc, "addons", {})
    monkeypatch.setattr(xbmc, "cond_visibility", dict(xbmc.cond_visibility))
    xbmcaddon.settings.update(tv_countries="IT", tv_epg_urls="https://epg.example/it.xml.gz")
    del xbmcgui.textviews[:]
    del xbmcgui.oks[:]
    return os.path.join(os.path.dirname(xbmcaddon.info["profile"]), "pvr.iptvsimple")


def test_tv_setup_installs_and_configures_iptvsimple(monkeypatch):
    pvr_dir = _tv_setup_env(monkeypatch)
    xbmcgui.yesno_answers[:] = [True, True]  # install IPTV Simple, replace its configuration

    run("?action=tv_setup")
    assert xbmcaddon.settings["tv_enabled"] is True
    assert "InstallAddon(pvr.iptvsimple)" in xbmc.builtins
    assert xbmc.addons["pvr.iptvsimple"]["enabled"] is True
    assert xbmcgui.oks and not xbmcgui.textviews
    with open(os.path.join(pvr_dir, "instance-settings-1.xml"), encoding="utf-8") as handle:
        conf = handle.read()
    assert '<setting id="m3uPath">special://profile/addon_data/plugin.video.worldtv/tv/channels.m3u</setting>' in conf
    assert '<setting id="epgPathType">0</setting>' in conf

    tv_dir = os.path.join(xbmcaddon.info["profile"], "tv")
    assert len(parse_m3u(open(os.path.join(tv_dir, "channels.m3u"), encoding="utf-8").read())) == 5
    assert "Rai.1.it" in open(os.path.join(tv_dir, "guide.xml"), encoding="utf-8").read()
    assert any(n[0] == "#30030 5 2" for n in xbmcgui.notifications)


def test_tv_setup_disables_other_clients_and_backs_up(monkeypatch):
    pvr_dir = _tv_setup_env(monkeypatch)
    xbmc.addons.update({
        "pvr.iptvsimple": {"name": "IPTV Simple Client", "enabled": True, "type": "xbmc.pvrclient"},
        "pvr.other": {"name": "Old PVR", "enabled": True, "type": "xbmc.pvrclient"},
        "plugin.video.x": {"name": "X", "enabled": True, "type": "xbmc.python.pluginsource"},
    })
    xbmc.cond_visibility["System.HasAddon(pvr.iptvsimple)"] = True
    os.makedirs(pvr_dir)
    for n in (1, 2):
        with open(os.path.join(pvr_dir, "instance-settings-%d.xml" % n), "w") as handle:
            handle.write("<settings>old %d</settings>" % n)
    xbmcgui.yesno_answers[:] = [True, True]  # disable others, replace configuration

    run("?action=tv_setup")
    assert xbmc.addons["pvr.other"]["enabled"] is False
    assert xbmc.addons["plugin.video.x"]["enabled"] is True
    assert xbmc.addons["pvr.iptvsimple"]["enabled"] is True
    assert sorted(os.listdir(pvr_dir)) == ["instance-settings-1.xml"]
    backups = [d for d in os.listdir(os.path.dirname(pvr_dir)) if d.startswith("pvr.iptvsimple.backup-")]
    assert len(backups) == 1
    assert sorted(os.listdir(os.path.join(os.path.dirname(pvr_dir), backups[0]))) == [
        "instance-settings-1.xml", "instance-settings-2.xml"]


def test_tv_setup_declined_shows_manual_steps(monkeypatch):
    pvr_dir = _tv_setup_env(monkeypatch)
    xbmcgui.yesno_answers[:] = [False]  # do not install IPTV Simple
    run("?action=tv_setup")
    assert not os.path.exists(pvr_dir)
    assert "special://profile/addon_data/plugin.video.worldtv/tv/channels.m3u" in xbmcgui.textviews[-1][1]


def test_tv_setup_kodi19_uses_addon_settings(monkeypatch):
    _tv_setup_env(monkeypatch)
    monkeypatch.setitem(xbmc.info_labels, "System.BuildVersion", "19.5")
    xbmc.addons["pvr.iptvsimple"] = {"name": "IPTV Simple Client", "enabled": True, "type": "xbmc.pvrclient"}
    xbmc.cond_visibility["System.HasAddon(pvr.iptvsimple)"] = True
    xbmcgui.yesno_answers[:] = [True]
    run("?action=tv_setup")
    assert xbmcaddon.settings["m3uPath"].endswith("/tv/channels.m3u")
    assert xbmcaddon.settings["epgPathType"] == "0"


def test_instance_settings_escaping():
    from resources.lib import pvrsetup
    xml = pvrsetup.build_instance_settings("TV & co", "/a<b>/c.m3u", "/g.xml")
    assert "TV &amp; co" in xml and "/a&lt;b&gt;/c.m3u" in xml
    import xml.etree.ElementTree as ET
    ET.fromstring(xml)


def test_auto_refresh_respects_settings_and_age(monkeypatch):
    from resources.lib.plugin import Plugin
    calls = []
    monkeypatch.setattr(Plugin, "tv_export", lambda self, silent=False: calls.append(silent))
    p = Plugin(["plugin://plugin.video.worldtv/", "-1", ""])
    xbmcaddon.settings["tv_enabled"] = False
    p.tv_auto_refresh()
    xbmcaddon.settings.update(tv_enabled=True, tv_refresh_hours=12)
    p.tv_auto_refresh()
    assert calls == [True]
    os.makedirs(p.tv_dir)
    with open(os.path.join(p.tv_dir, "last_export"), "w") as handle:
        import time
        handle.write(str(int(time.time())))
    p.tv_auto_refresh()
    assert calls == [True]


def test_service_starts_and_stops():
    from resources.lib import service
    service.run()  # stub Monitor aborts immediately


def test_unsafe_xml_refused(tmp_path):
    import pytest
    bomb = tmp_path / "bomb.xml"
    bomb.write_text('<?xml version="1.0"?><!DOCTYPE tv [<!ENTITY a "aaaa">]><tv>&a;</tv>')
    with pytest.raises(ValueError):
        livetv.read_epg_channels(str(bomb))
    ok = tmp_path / "ok.xml"
    ok.write_text('<?xml version="1.0"?><!DOCTYPE tv SYSTEM "xmltv.dtd"><tv><channel id="a"><display-name>A</display-name></channel></tv>')
    assert livetv.read_epg_channels(str(ok)) == {"a": ["A"]}


# -- Italian numbering, regions, genres ------------------------------------------------

ITALY_M3U = "#EXTM3U\n" + "".join(
    '#EXTINF:-1 tvg-id="%s" group-title="%s",%s\nhttp://it/%d.m3u8\n' % (tid, grp, name, i)
    for i, (tid, grp, name) in enumerate([
        ("Canale5.it@SD", "General", "Canale 5 [Geo-blocked]"),
        ("Canale5.it@HD", "General", "Canale 5 HD (1080p)"),
        ("Rai1.it@SD", "General", "Rai 1 (1080p)"),
        ("LaCTV.it@SD", "General", "La C TV (720p)"),
        ("Telefriuli.it@SD", "General", "Telefriuli (720p)"),
        ("", "Religious", "Tele Sicilia Sacra (576p)"),
        ("TV2000.it@SD", "Religious", "TV 2000 (720p)"),
        ("DeejayTV.it@SD", "Music", "Deejay TV (1080p)"),
    ]))
DATA_DIR = os.path.join(os.path.dirname(livetv.__file__), "..", "data")


def test_country_tv_regions_and_numbers():
    from resources.lib import localtv
    tv = localtv.CountryTV.load(DATA_DIR, "IT")
    chans = localtv.dedupe(parse_m3u(ITALY_M3U))
    assert [c.name for c in chans][:2] == ["Canale 5 HD (1080p)", "Rai 1 (1080p)"]  # best stream kept
    regions = dict((c.name, tv.region_of(c)) for c in chans)
    assert regions["La C TV (720p)"] == "IT-78"            # known local channel
    assert regions["Tele Sicilia Sacra (576p)"] == "IT-82"  # keyword in the name
    assert regions["Rai 1 (1080p)"] is None and regions["Deejay TV (1080p)"] is None
    numbers = [(n, c.name) for n, c in localtv.numbered(chans, tv, "IT-78")]
    assert numbers[:4] == [(1, "Rai 1 (1080p)"), (5, "Canale 5 HD (1080p)"),
                           (10, "La C TV (720p)"), (28, "TV 2000 (720p)")]
    assert [n for n, _ in numbers[4:]] == [100, 101, 102]
    assert ("IT-78", "Calabria") in tv.regions() and len(tv.regions()) == 20


def test_export_italy_with_region_and_genres(tmp_path):
    pages = {
        "https://iptv-org.github.io/iptv/countries/it.m3u": ITALY_M3U,
        "https://iptv-org.github.io/iptv/categories/religious.m3u": (
            "#EXTM3U\n#EXTINF:-1 tvg-id=\"TV2000.it@SD\",TV 2000\nhttp://it/6.m3u8\n"
            "#EXTINF:-1 tvg-id=\"TeleVaticano.va@SD\",Vatican TV\nhttp://va/1.m3u8\n"
            "#EXTINF:-1 tvg-id=\"GodTV.us@SD\",God TV\nhttp://us/1.m3u8\n"),
        "https://iptv-org.github.io/iptv/languages/ita.m3u": (
            "#EXTM3U\n#EXTINF:-1,Vatican TV\nhttp://va/1.m3u8\n"),
    }
    fetcher = FakeFetcher(pages)
    catalog = IptvOrg(fetcher, data_dir=DATA_DIR)
    out = tmp_path / "tv"
    res = livetv.export(catalog, fetcher, str(out), ["IT"], data_dir=DATA_DIR, region="IT-78",
                        genres=["religious"], genre_languages=["ita"], language="it")
    assert res.errors == []
    rows = parse_m3u((out / "channels.m3u").read_text(encoding="utf-8"))
    by_name = dict((c.name, c) for c in rows)
    assert "Telefriuli" not in by_name                   # other region dropped
    assert "God TV" not in by_name                       # not in Italian
    assert by_name["La C TV"].groups == ["Italy", "Calabria", "Generalisti"]
    assert by_name["TV 2000"].groups == ["Italy", "Religione"]
    assert by_name["Vatican TV"].groups == ["Religione"]
    assert rows[0].name == "Rai 1"  # tags such as "(1080p)" removed

    res = livetv.export(catalog, fetcher, str(out), ["IT"], data_dir=DATA_DIR, region="IT-78",
                        other_regions=True, numbering=False)
    rows = parse_m3u((out / "channels.m3u").read_text(encoding="utf-8"))
    assert "Telefriuli" in [c.name for c in rows]
    assert rows[0].name == "Canale 5 HD"  # playlist order without numbering


def test_category_names():
    from resources.lib.localtv import category_name
    assert category_name("Movies", "it") == "Film"
    assert category_name("movies", "en") == "Movies"
    assert category_name("Undefined", "it") is None


def test_inputstream_adaptive_props():
    hls = Channel("A", "https://x/live.m3u8?t=1", headers={"Referer": "https://r/"})
    ts = Channel("B", "http://x/stream.ts")
    own = Channel("C", "https://x/c.m3u8", props={"inputstream": "inputstream.ffmpegdirect"})
    text = livetv.build_m3u([(1, hls, []), (2, ts, []), (3, own, [])], {}, adaptive_kodi=21)
    chans = parse_m3u(text)
    assert chans[0].props["inputstream"] == "inputstream.adaptive"
    assert "inputstream.adaptive.manifest_type" not in chans[0].props          # Kodi 21+
    assert chans[0].props["inputstream.adaptive.stream_headers"] == "Referer=https%3A%2F%2Fr%2F"
    assert chans[1].props == {} and chans[2].props == {"inputstream": "inputstream.ffmpegdirect"}
    assert livetv.adaptive_props(Channel("D", "https://x/d.mpd"), 20)["inputstream.adaptive.manifest_type"] == "mpd"
    assert "KODIPROP" not in livetv.build_m3u([(1, hls, [])], {})               # disabled


def test_dedupe_avoids_bare_ip_and_plain_http():
    from resources.lib import localtv
    text = (
        '#EXTM3U\n'
        '#EXTINF:-1 tvg-id="Canale5.it@HD",Canale 5 HD (1080p)\n'
        'https://n-5-1.eu.cdn-redge.media/livehls/canale_5/playlist.m3u8\n'
        '#EXTINF:-1 tvg-id="Canale5.it@HD",Canale 5 HD\n'
        'http://185.227.34.62/stream/17/index.m3u8\n'
        '#EXTINF:-1 tvg-id="Canale5.it@SD",Canale 5 [Geo-blocked]\n'
        'https://live3-mediaset-it.akamaized.net/Content/live/channel(C5)/index.m3u8\n'
        '#EXTINF:-1 tvg-id="Canale5.it@HD",Canale 5 HD\n'
        'https://live02-seg.msf.cdn.mediaset.net/live/ch-c5/c5-clr.isml/index.m3u8\n'
    )
    (best,) = localtv.dedupe(parse_m3u(text))
    assert "cdn-redge.media" in best.url       # real host, https, not geo-blocked, best resolution
    only_ip = parse_m3u('#EXTM3U\n#EXTINF:-1 tvg-id="X.it",X\nhttp://1.2.3.4/x.m3u8\n'
                        '#EXTINF:-1 tvg-id="X.it",X (720p)\nhttps://cdn.example.org/x.m3u8\n')
    assert localtv.dedupe(only_ip)[0].url.startswith("https://cdn.example.org")


MASTER = (
    "#EXTM3U\n"
    '#EXT-X-STREAM-INF:PROGRAM-ID=1,BANDWIDTH=1192000,RESOLUTION=960x540\nplaylist.m3u8?bitrate=1192000\n'
    '#EXT-X-STREAM-INF:PROGRAM-ID=1,BANDWIDTH=8192000,RESOLUTION=1920x1080\nplaylist.m3u8?bitrate=8192000\n'
    '#EXT-X-STREAM-INF:PROGRAM-ID=1,BANDWIDTH=5192000,RESOLUTION=1280x720\nplaylist.m3u8?bitrate=5192000\n'
)


def test_pick_variant():
    url = "https://n-5-1.eu.cdn-redge.media/live/canale_5/playlist.m3u8"
    assert livetv.pick_variant(MASTER, url).endswith("canale_5/playlist.m3u8?bitrate=1192000")
    assert livetv.pick_variant(MASTER, url, max_bandwidth=6000000).endswith("bitrate=5192000")
    assert livetv.pick_variant(MASTER, url, max_bandwidth=100).endswith("bitrate=1192000")  # all too big: lowest
    assert livetv.pick_variant("#EXTM3U\n#EXTINF:2,\nseg.ts\n", url) is None               # not a master
    assert livetv.pick_variant(MASTER.split("#EXT-X-STREAM-INF")[0] + "#EXT-X-STREAM-INF:BANDWIDTH=1\nonly.m3u8\n", url) is None


def test_pin_variants_only_for_listed_hosts_and_never_worse():
    from resources.lib.m3u import Channel
    master_url = "https://n-5-1.eu.cdn-redge.media/live/canale_5/playlist.m3u8"
    other_url = "https://other.example.org/live/playlist.m3u8"
    rows = [(5, Channel("Canale 5", master_url, tvg_id="Canale5.it"), ["Italia"]),
            (6, Channel("Other", other_url), ["Italia"]),
            (7, Channel("Broken", "https://x.cdn-redge.media/b.m3u8"), ["Italia"])]

    class Fetcher(object):
        calls = []

        def get_text(self, url, ttl=None):
            self.calls.append(url)
            if "x.cdn-redge" in url:
                raise IOError("offline")
            return MASTER

    fetcher = Fetcher()
    new_rows, ids, pinned = livetv.pin_variants(rows, {master_url: "Canale5.it@HD"}, fetcher)
    assert pinned == 1 and fetcher.calls == [master_url, "https://x.cdn-redge.media/b.m3u8"]
    assert new_rows[0][1].url.endswith("bitrate=1192000") and new_rows[0][1].tvg_id == "Canale5.it"
    assert ids[new_rows[0][1].url] == "Canale5.it@HD"          # guide id follows the new link
    assert new_rows[1][1].url == other_url and new_rows[2][1].url.endswith("/b.m3u8")
    assert master_url == rows[0][1].url                         # input untouched


def test_dedupe_keeps_the_plain_channel_before_regional_feeds():
    from resources.lib import localtv
    text = (
        '#EXTM3U\n'
        '#EXTINF:-1 tvg-id="Rai3.it@BISFJK",Rai 3 BIS FJK (408p)\n'
        'https://tgrfriulibis-live.akamaized.net/hls/playlist.m3u8\n'
        '#EXTINF:-1 tvg-id="Rai3.it@HD",Rai 3 (1080p)\n'
        'http://team-tv.co:81/rai3/index.m3u8\n'
        '#EXTINF:-1 tvg-id="Rai3.it@FriuliVeneziaGiulia",Rai 3 Friuli Venezia Giulia (408p)\n'
        'https://tgrfriuli-live.akamaized.net/hls/playlist.m3u8\n'
        '#EXTINF:-1 tvg-id="DeAKids.it@Plus1",DeA Kids +1 (720p)\n'
        'https://example.org/deakids-plus1.m3u8\n'
        '#EXTINF:-1 tvg-id="DeAKids.it@SD",DeA Kids (576p)\n'
        'https://example.org/deakids.m3u8\n'
    )
    names = [c.name for c in localtv.dedupe(parse_m3u(text))]
    assert names == ["Rai 3 (1080p)", "DeA Kids (576p)"]
    only_special = parse_m3u('#EXTM3U\n#EXTINF:-1 tvg-id="X.it@Plus1",X +1\nhttps://e.org/x.m3u8\n')
    assert [c.name for c in localtv.dedupe(only_special)] == ["X +1"]   # still shown when it is all there is


def test_export_keeps_previous_lists_when_nothing_downloads(tmp_path):
    pages = {"https://iptv-org.github.io/iptv/countries/it.m3u": ITALY_M3U}
    out = tmp_path / "tv"
    fetcher = FakeFetcher(pages)
    catalog = IptvOrg(fetcher, data_dir=DATA_DIR)
    good = livetv.export(catalog, fetcher, str(out), ["IT"], data_dir=DATA_DIR, region="IT-78")
    assert good.channels > 0
    m3u_before = (out / "channels.m3u").read_text(encoding="utf-8")
    guide_before = (out / "guide.xml").read_text(encoding="utf-8")
    (out / "guide.xml").write_text(guide_before + "<!-- " + "x" * 300 + " -->", encoding="utf-8")
    guide_before = (out / "guide.xml").read_text(encoding="utf-8")

    offline = FakeFetcher({})               # nothing can be downloaded any more
    bad = livetv.export(IptvOrg(offline, data_dir=DATA_DIR), offline, str(out), ["IT"], data_dir=DATA_DIR,
                        region="IT-78")
    assert bad.channels == 0 and bad.errors
    assert (out / "channels.m3u").read_text(encoding="utf-8") == m3u_before
    assert (out / "guide.xml").read_text(encoding="utf-8") == guide_before

    fresh = tmp_path / "fresh"              # first run ever: an empty list is written
    livetv.export(IptvOrg(offline, data_dir=DATA_DIR), offline, str(fresh), ["IT"], data_dir=DATA_DIR)
    assert (fresh / "channels.m3u").read_text(encoding="utf-8").strip() == "#EXTM3U"


def test_self_test_and_last_errors(tmp_path):
    pages = {"https://iptv-org.github.io/iptv/countries/it.m3u": ITALY_M3U}
    fetcher = FakeFetcher(pages)
    fetcher._download = lambda url: pages[url]          # the real Fetcher has this method
    catalog = IptvOrg(fetcher, data_dir=DATA_DIR)
    lines = livetv.self_test(catalog, fetcher, "IT", {}, DATA_DIR)
    assert lines[0].startswith("base address: ") and lines[1].startswith("download: ") and "numbered:" in lines[-1]

    pages["https://iptv-org.github.io/iptv/countries/it.m3u"] = "<html>blocked</html>"
    lines = livetv.self_test(catalog, fetcher, "IT", {}, DATA_DIR)
    assert "0 channels" in lines[1] and "blocked" in lines[2]

    def boom(url):
        raise IOError("Connection reset")
    fetcher._download = boom
    assert "download: OSError Connection reset (test_livetv.py:" in livetv.self_test(catalog, fetcher, "IT")[1]

    offline = FakeFetcher({})
    out = tmp_path / "tv"
    livetv.export(IptvOrg(offline, data_dir=DATA_DIR), offline, str(out), ["IT"], data_dir=DATA_DIR)
    assert livetv.last_errors(str(out)) and "IT" in livetv.last_errors(str(out))[0]


def test_pvr_clients_found_under_both_type_names():
    from resources.lib import pvrsetup
    xbmc.addons.clear()
    xbmc.addons["pvr.new"] = {"name": "New style", "enabled": True, "type": "kodi.pvrclient"}
    xbmc.addons["pvr.old"] = {"name": "Old style", "enabled": True, "type": "xbmc.pvrclient"}
    xbmc.addons["pvr.off"] = {"name": "Off", "enabled": False, "type": "kodi.pvrclient"}
    assert pvrsetup.enabled_pvr_clients(xbmc) == [("pvr.new", "New style"), ("pvr.old", "Old style")]
