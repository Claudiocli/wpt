from conftest import SAMPLE_M3U
from resources.lib.m3u import Channel, parse_m3u


def test_parse_basic_fields():
    chans = parse_m3u(SAMPLE_M3U)
    assert len(chans) == 5
    rai = chans[0]
    assert rai.name == "Rai 1 (1080p) [Geo-blocked]"
    assert rai.url == "https://example.org/rai1/index.m3u8"
    assert rai.logo == "https://example.org/rai1.png"
    assert rai.group == "General"
    assert rai.tvg_id == "Rai1.it@SD"
    assert rai.geo_blocked and not rai.not_247


def test_vlcopt_headers():
    news = parse_m3u(SAMPLE_M3U)[1]
    assert news.headers == {"User-Agent": "Mozilla/5.0 Test", "Referer": "https://www.example.org/"}
    assert news.kodi_url() == ("https://example.org/news/playlist.m3u8?token=1|"
                               "User-Agent=Mozilla%2F5.0%20Test&Referer=https%3A%2F%2Fwww.example.org%2F")


def test_comma_in_title_and_multiple_groups():
    kids = parse_m3u(SAMPLE_M3U)[2]
    assert kids.name == 'Cartoon "Fun", Channel [Not 24/7]'
    assert kids.groups == ["Kids", "Animation"]
    assert kids.not_247
    assert kids.headers == {}


def test_tvg_name_fallback_kodiprop_and_pipe_headers():
    dash = parse_m3u(SAMPLE_M3U)[3]
    assert dash.name == "Name From Attr"
    assert dash.url == "https://example.org/dash/manifest.mpd"
    assert dash.headers == {"User-Agent": "Kodi", "Referer": "https://ref.example/"}
    assert dash.props == {"inputstream.adaptive.license_type": "clearkey"}


def test_url_without_extinf():
    bare = parse_m3u(SAMPLE_M3U)[4]
    assert bare.name == bare.url == "https://example.org/bare-url.m3u8"


def test_headers_do_not_leak_between_entries():
    chans = parse_m3u(SAMPLE_M3U)
    assert chans[2].headers == {} and chans[4].headers == {}


def test_bom_and_crlf():
    text = "﻿#EXTM3U\r\n#EXTINF:-1,One\r\nhttp://a/1\r\n"
    chans = parse_m3u(text)
    assert [(c.name, c.url) for c in chans] == [("One", "http://a/1")]


def test_roundtrip_dict():
    for ch in parse_m3u(SAMPLE_M3U):
        assert Channel.from_dict(ch.to_dict()) == ch
