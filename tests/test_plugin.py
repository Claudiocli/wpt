"""Drive the whole plugin through the fake Kodi modules."""
import json
import os
import time
from urllib.parse import parse_qsl, urlparse

import pytest

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
from conftest import ADDON, SAMPLE_M3U
from resources.lib import plugin as plugin_mod
from resources.lib.fetcher import Fetcher

BASE = "plugin://plugin.video.worldtv/"
PAGES = {
    "https://iptv-org.github.io/iptv/countries/it.m3u": SAMPLE_M3U,
    "https://iptv-org.github.io/iptv/index.m3u": SAMPLE_M3U,
    "https://my.example/list.m3u": "#EXTM3U\n#EXTINF:-1,My Channel\nhttp://my.example/1.ts\n",
}


@pytest.fixture(autouse=True)
def kodi(tmp_path, monkeypatch):
    xbmcaddon.info.update(path=ADDON, profile=str(tmp_path / "profile"))
    xbmcaddon.settings.clear()
    xbmcaddon.settings.update(use_isa=True, cache_hours=12, group_by_category=True,
                              hide_not_247=False, hide_geo_blocked=False)
    xbmcplugin.reset()
    del xbmcgui.notifications[:]
    del xbmc.builtins[:]

    def fake_download(self, url):
        if url not in PAGES:
            raise IOError("404 " + url)
        return PAGES[url]
    monkeypatch.setattr(Fetcher, "_download", fake_download)
    os.makedirs(str(tmp_path / "profile"))
    (tmp_path / "profile" / "disclaimer_accepted").write_text("1")


def run(query=""):
    xbmcplugin.reset()
    plugin_mod.Plugin([BASE, "1", query]).run()
    return xbmcplugin.directory


def params_of(url):
    return dict(parse_qsl(urlparse(url).query))


def labels():
    return [item.label for _, item, _ in xbmcplugin.directory["items"]]


def test_root_menu():
    d = run()
    assert d["succeeded"] is True
    assert labels() == ["#30138", "#30143", "#30000", "#30001", "#30002", "#30003", "#30006", "#30004", "#30005", "#30028", "#30052", "#30007"]


def test_countries_use_bundled_fallback_with_flags():
    d = run("?action=countries")
    assert d["succeeded"]
    by_label = {item.label: (url, item) for url, item, _ in d["items"]}
    url, item = by_label["Italy"]
    assert params_of(url) == {"action": "list", "kind": "countries", "code": "IT", "title": "Italy"}
    assert item.art["thumb"].endswith("/it.png")


def test_small_country_list_is_flat_and_playable():
    run("?action=list&kind=countries&code=IT")
    items = xbmcplugin.directory["items"]
    assert len(items) == 5  # less than 20 channels -> no sub-folders
    assert all(not is_folder for _, _, is_folder in items)
    assert all(item.getProperty("IsPlayable") == "true" for _, item, _ in items)


def test_grouping_when_many_channels(monkeypatch):
    big = "#EXTM3U\n" + "".join(
        '#EXTINF:-1 group-title="%s",Ch %d\nhttp://x/%d\n' % ("News" if i % 2 else "Sport", i, i) for i in range(30))
    monkeypatch.setitem(PAGES, "https://iptv-org.github.io/iptv/countries/de.m3u", big)
    run("?action=list&kind=countries&code=DE")
    assert labels() == ["[B]#30008[/B] (30)", "News (15)", "Sport (15)"]
    news_url = xbmcplugin.directory["items"][1][0]
    run("?" + urlparse(news_url).query)
    assert len(xbmcplugin.directory["items"]) == 15
    run("?action=list&kind=countries&code=DE")
    all_url = xbmcplugin.directory["items"][0][0]
    assert len(run("?" + urlparse(all_url).query)["items"]) == 30


def test_filters_applied():
    xbmcaddon.settings.update(hide_geo_blocked=True, hide_not_247=True)
    run("?action=list&kind=countries&code=IT")
    assert len(labels()) == 3


def test_network_error_fails_gracefully():
    d = run("?action=list&kind=countries&code=ZZ")
    assert d["succeeded"] is False
    assert xbmcgui.notifications


def _play_url(index):
    run("?action=list&kind=countries&code=IT")
    return xbmcplugin.directory["items"][index][0]


def test_play_hls_with_headers_uses_isa():
    url = _play_url(1)
    run("?" + urlparse(url).query)
    item = xbmcplugin.resolved["item"]
    assert xbmcplugin.resolved["succeeded"]
    assert item.getPath() == "https://example.org/news/playlist.m3u8?token=1"
    assert item.properties["inputstream"] == "inputstream.adaptive"
    assert "manifest_type" not in " ".join(item.properties)  # Kodi 21+
    assert "Referer=https%3A%2F%2Fwww.example.org%2F" in item.properties["inputstream.adaptive.stream_headers"]


def test_play_without_isa_puts_headers_in_url():
    xbmcaddon.settings["use_isa"] = False
    url = _play_url(1)
    run("?" + urlparse(url).query)
    item = xbmcplugin.resolved["item"]
    assert item.getPath().startswith("https://example.org/news/playlist.m3u8?token=1|User-Agent=")
    assert "inputstream" not in item.properties


def test_kodi19_sets_manifest_type(monkeypatch):
    monkeypatch.setitem(xbmc.info_labels, "System.BuildVersion", "19.5")
    run("?" + urlparse(_play_url(0)).query)
    assert xbmcplugin.resolved["item"].properties["inputstream.adaptive.manifest_type"] == "hls"


def test_play_updates_recent():
    run("?" + urlparse(_play_url(2)).query)
    run("?" + urlparse(_play_url(0)).query)
    run("?action=recent")
    assert labels()[1:] == ["Rai 1 (1080p) [Geo-blocked]", 'Cartoon "Fun", Channel [Not 24/7]']
    run("?action=recent_clear")
    run("?action=recent")
    assert labels() == []


def test_favourites_add_remove():
    run("?action=list&kind=countries&code=IT")
    _, item, _ = xbmcplugin.directory["items"][0]
    label, command = item.context[0]
    assert label == "#30010"
    add_url = command[len("RunPlugin("):-1]
    run("?" + urlparse(add_url).query)
    assert "Container.Refresh" in xbmc.builtins
    run("?action=favourites")
    assert labels() == ["Rai 1 (1080p) [Geo-blocked]"]
    _, fav_item, _ = xbmcplugin.directory["items"][0]
    assert fav_item.context[0][0] == "#30011"
    run("?" + urlparse(fav_item.context[0][1][len("RunPlugin("):-1]).query)
    run("?action=favourites")
    assert labels() == []


def test_search_includes_custom_playlists():
    xbmcaddon.settings.update(custom_name_1="Mine", custom_url_1="https://my.example/list.m3u")
    xbmcgui.input_answers.append("channel")
    run("?action=search&q=")
    assert sorted(labels()) == ['Cartoon "Fun", Channel [Not 24/7]', "My Channel"]
    run("?action=search")
    assert labels() == ["[B]#30024[/B]", "channel"]


def test_custom_playlists():
    run("?action=custom")
    assert xbmcaddon.opened_settings  # nothing configured -> open settings
    xbmcaddon.settings.update(custom_name_2="Mine", custom_url_2="https://my.example/list.m3u")
    run("?action=custom")
    assert labels() == ["Mine"]
    run("?" + urlparse(xbmcplugin.directory["items"][0][0]).query)
    assert labels() == ["My Channel"]


def test_unknown_action():
    assert run("?action=nope")["succeeded"] is False


def test_play_payload_is_json():
    data = params_of(_play_url(0))
    assert data["action"] == "play"
    assert json.loads(data["ch"])["tvg_id"] == "Rai1.it@SD"


def test_other_group_with_empty_name(monkeypatch):
    big = "#EXTM3U\n" + "".join(
        '#EXTINF:-1 group-title="%s",Ch %d\nhttp://x/%d\n' % ("News" if i % 2 else "", i, i) for i in range(30))
    monkeypatch.setitem(PAGES, "https://iptv-org.github.io/iptv/countries/fr.m3u", big)
    run("?action=list&kind=countries&code=FR")
    assert labels()[1] == "#30009 (15)"
    run("?" + urlparse(xbmcplugin.directory["items"][1][0]).query)
    assert len(labels()) == 15 and all(not f for _, _, f in xbmcplugin.directory["items"])


def test_disclaimer_shown_once(tmp_path):
    os.remove(os.path.join(xbmcaddon.info["profile"], "disclaimer_accepted"))
    xbmcgui.yesno_answers[:] = [False]
    assert run()["succeeded"] is False  # declined: nothing is shown
    xbmcgui.yesno_answers[:] = [True]
    assert run()["succeeded"] is True
    assert run()["succeeded"] is True  # accepted once, not asked again (no answers left)


def test_paid_and_adult_channels_hidden(monkeypatch):
    page = "#EXTM3U\n" + "".join("#EXTINF:-1 group-title=\"%s\",%s\nhttp://x/%d\n" % (g, n, i) for i, (n, g) in enumerate([
        ("Sky Sport Uno", "Sports"), ("Sky TG24", "News"), ("DAZN 1", "Sports"), ("Rai 1", "General"),
        ("Hot Channel", "XXX"), ("Canal+ Sport", "Sports")]))
    monkeypatch.setitem(PAGES, "https://iptv-org.github.io/iptv/countries/sm.m3u", page)
    run("?action=list&kind=countries&code=SM")
    assert sorted(labels()) == ["Rai 1", "Sky TG24"]
    xbmcaddon.settings.update(hide_paid=False, hide_adult=False)
    run("?action=list&kind=countries&code=SM")
    assert len(labels()) == 6


# -- Italian numbering, regions and choices --------------------------------------------

ITALY = "#EXTM3U\n" + "".join(
    '#EXTINF:-1 tvg-id="%s" group-title="%s",%s\nhttp://it/%d.m3u8\n' % (tid, grp, name, i)
    for i, (tid, grp, name) in enumerate(
        [("Canale5.it@HD", "General", "Canale 5 HD"), ("Rai1.it@SD", "General", "Rai 1"),
         ("LaCTV.it@SD", "General", "La C TV"), ("Telefriuli.it@SD", "General", "Telefriuli")]
        + [("X%d.it@SD" % n, "Music", "Music %02d" % n) for n in range(20)]))


def test_italy_has_regions_folder_and_numbered_list(monkeypatch):
    monkeypatch.setitem(PAGES, "https://iptv-org.github.io/iptv/countries/it.m3u", ITALY)
    run("?action=list&kind=countries&code=IT")
    assert labels()[:2] == ["[B]#30008[/B] (24)", "[B]#30047[/B]"]
    all_url, regions_url = [u for u, _, _ in xbmcplugin.directory["items"][:2]]

    run("?" + urlparse(all_url).query)
    assert labels()[:3] == ["1 - Rai 1", "5 - Canale 5 HD", "100 - La C TV"]

    xbmcaddon.settings["tv_region"] = "IT-78"
    run("?" + urlparse(all_url).query)
    assert labels()[:3] == ["1 - Rai 1", "5 - Canale 5 HD", "10 - La C TV"]
    assert "Telefriuli" not in " ".join(labels())  # other region hidden

    run("?" + urlparse(regions_url).query)
    assert "[B]Calabria[/B]" in labels() and len(labels()) == 20
    friuli = [u for u, item, _ in xbmcplugin.directory["items"] if item.label == "Friuli Venezia Giulia"][0]
    run("?" + urlparse(friuli).query)
    assert labels() == ["10 - Telefriuli"]


def test_choose_region_countries_genres():
    xbmcgui.select_answers[:] = [3]  # 0 = none, then Abruzzo, Basilicata, Calabria...
    plugin_mod.Plugin([BASE, "-1", "?action=choose_region"]).run()
    heading, options, _ = xbmcgui.selects[-1]
    assert options[0] == "#30046" and options[3] == "Calabria"
    assert xbmcaddon.settings["tv_region"] == "IT-78"

    xbmcgui.select_answers[:] = [[0, 1]]
    plugin_mod.Plugin([BASE, "-1", "?action=choose_countries"]).run()
    assert len(xbmcaddon.settings["tv_countries"].split()) == 2

    xbmc.language[0] = "it"
    try:
        xbmcgui.select_answers[:] = [[0]]
        plugin_mod.Plugin([BASE, "-1", "?action=choose_genres"]).run()
        heading, options, preselect = xbmcgui.selects[-1]
        assert "Documentari" in options and "XXX" not in options
        assert xbmcaddon.settings["tv_genres"] == "animation"
    finally:
        xbmc.language[0] = "en"


def test_diagnostics_screen(tmp_path, monkeypatch):
    import xbmcvfs
    log_dir = tmp_path / "log"
    log_dir.mkdir()
    (log_dir / "kodi.log").write_text(
        "2026-12-07 info <general>: hello\n"
        "2026-12-07 error <general>: ERROR: AddOnLog: pvr.iptvsimple: Failed to load playlist\n"
        "2026-12-07 error <general>: ERROR: something unrelated\n", encoding="utf-8")
    monkeypatch.setattr(xbmcvfs, "translatePath",
                        lambda p: str(log_dir) if p == "special://logpath" else p)
    pvr_dir = os.path.join(os.path.dirname(xbmcaddon.info["profile"]), "pvr.iptvsimple")
    os.makedirs(pvr_dir)
    with open(os.path.join(pvr_dir, "instance-settings-1.xml"), "w") as handle:
        handle.write('<settings version="2"><setting id="m3uPath">/x/channels.m3u</setting></settings>')
    with open(os.path.join(pvr_dir, "instance-settings-2.xml"), "w") as handle:
        handle.write("<settings broken")
    monkeypatch.setattr(xbmc, "addons", {"pvr.iptvsimple": {"name": "IPTV Simple", "enabled": True,
                                                            "type": "xbmc.pvrclient"}})
    del xbmcgui.textviews[:]
    monkeypatch.setattr(plugin_mod, "probe", lambda url: "Name or service not known" if "github.io" in url else "OK")
    run("?action=diagnostics")
    text = xbmcgui.textviews[-1][1]
    assert "iptv-org.github.io: Name or service not known" in text and "raw.githubusercontent.com: OK" in text
    assert "pvr.iptvsimple: Failed to load playlist" in text and "unrelated" not in text
    assert "/x/channels.m3u" in text and "instance-settings-2.xml:[/B] {'ERROR'" in text
    assert "PVR attivi / enabled:[/B] pvr.iptvsimple" in text


def test_tv_inputstream_adaptive_is_optional_and_off_by_default():
    import re
    root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plugin.video.worldtv", "resources")
    xml = open(os.path.join(root, "settings.xml"), encoding="utf-8").read()
    block = re.search(r'<setting id="tv_use_isa"[^>]*label="(\d+)".*?<default>(\w+)</default>', xml, re.S)
    assert block and block.group(2) == "false"
    po = open(os.path.join(root, "language", "resource.language.en_gb", "strings.po"), encoding="utf-8").read()
    assert 'msgctxt "#%s"' % block.group(1) in po
    src = open(os.path.join(root, "lib", "plugin.py"), encoding="utf-8").read()
    assert 'setting_bool("tv_use_isa", False)' in src


def test_on_air_screen(tmp_path):
    from resources.lib import onair
    tv = os.path.join(xbmcaddon.info["profile"], "tv")
    os.makedirs(tv)
    now = int(time.time())
    channel = {"name": "Rai 1", "url": "http://r/1.m3u8"}
    index = {"generated": now, "channels": [
        {"number": 1, "name": "Rai 1", "channel": channel,
         "programmes": [[now - 600, now + 600, "News", "Details"], [now + 600, now + 3600, "Film", ""]]},
        {"number": 10, "name": "Local", "channel": {"name": "Local", "url": "http://l/1.m3u8"}, "programmes": []}]}
    onair.write_index(os.path.join(tv, "onair.json"), index)
    d = run("?action=onair")
    assert d["succeeded"] is True and len(d["items"]) == 2
    first, second = (item for _, item, _ in d["items"])
    assert "News" in first.label and "[B]1[/B]" in first.label
    assert "#30142" in second.label                                 # guide not available
    assert os.path.isfile(os.path.join(tv, "onair.json"))

    os.remove(os.path.join(tv, "onair.json"))
    d = run("?action=onair")
    assert d["succeeded"] is False


def test_teletext_window(tmp_path):
    from resources.lib import onair
    tv = os.path.join(xbmcaddon.info["profile"], "tv")
    os.makedirs(tv)
    now = int(time.time())
    chans = [{"number": n, "name": "Ch %d" % n, "channel": {"name": "Ch %d" % n, "url": "http://c/%d.m3u8" % n},
              "programmes": [[now - 60, now + 600, "News", ""]]} for n in range(1, 4)]
    onair.write_index(os.path.join(tv, "onair.json"), {"generated": now, "channels": chans})
    del xbmcgui.windows[:]
    d = run("?action=teletext")
    window = xbmcgui.windows[0]
    assert window.shown and d["succeeded"] is False
    texts = [c.label for c in window.controls]
    assert "P100" in texts and "CH 1" in texts and "CH 3" in texts

    window.onAction(xbmcgui.Action(xbmcgui.ACTION_MOVE_DOWN))      # second channel
    window.onAction(xbmcgui.Action(xbmcgui.ACTION_SELECT_ITEM))
    assert window.closed
    assert any(b.startswith("PlayMedia(") and "action=play" in b for b in xbmc.builtins)

    window2 = xbmcgui.Window()
    assert not window2.closed
    os.remove(os.path.join(tv, "onair.json"))
    d = run("?action=teletext")
    assert d["succeeded"] is False and len(xbmcgui.windows) == 2   # no data: no new window


def test_debug_log_setting_and_failures(tmp_path, monkeypatch):
    from resources.lib import debuglog
    path = os.path.join(xbmcaddon.info["profile"], "debug.log")
    run("?action=root")
    assert not os.path.exists(path)                                   # off by default
    xbmcaddon.settings["debug_log"] = True
    monkeypatch.setattr(plugin_mod.Plugin, "root", lambda self: 1 / 0)
    d = run("?action=root")
    text = open(path, encoding="utf-8").read()
    assert "action=root" in text and "ZeroDivisionError" in text and d["succeeded"] is False
    run("?action=debug_view")
    assert xbmcgui.textviews and "ZeroDivisionError" in xbmcgui.textviews[-1][1]
    run("?action=debug_clear")
    assert not os.path.exists(path)
    xbmcaddon.settings["debug_log"] = False
    debuglog.configure(None, False)


def test_teletext_window_failure_is_reported(tmp_path, monkeypatch):
    from resources.lib import onair, teletext_ui
    tv = os.path.join(xbmcaddon.info["profile"], "tv")
    os.makedirs(tv)
    now = int(time.time())
    onair.write_index(os.path.join(tv, "onair.json"), {"generated": now, "channels": [
        {"number": 1, "name": "A", "channel": {"name": "A", "url": "http://a"}, "programmes": []}]})

    def broken(*args, **kwargs):
        raise RuntimeError("no skin")
    monkeypatch.setattr(teletext_ui, "TeletextWindow", broken)
    del xbmcgui.oks[:]
    d = run("?action=teletext")
    assert d["succeeded"] is False and any("no skin" in m for m in xbmcgui.oks)
