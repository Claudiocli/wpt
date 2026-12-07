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
    text = livetv.build_m3u([(ch, "Italy")], {"http://x/1.m3u8": "Epg.A"})
    back = parse_m3u(text)[0]
    assert back.tvg_id == "Epg.A" and back.group == "Italy" and back.name == ch.name
    assert back.headers == {"Referer": "http://r/"} and back.props == ch.props
    assert 'tvg-chno="1"' in text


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
                        epg_urls=["https://epg.example/it.xml.gz"])
    assert res.channels == 6 and res.with_guide == 2 and res.programmes == 2
    assert len(res.errors) == 1  # country "ZZ" does not exist

    m3u = parse_m3u((out / "channels.m3u").read_text(encoding="utf-8"))
    assert m3u[0].name == "My fav" and m3u[0].group == "Favourites"
    assert m3u[1].tvg_id == "Rai.1.it" and m3u[1].group == "Italy"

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
