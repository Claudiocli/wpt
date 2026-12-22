import json
import os

import pytest
from conftest import ADDON, SAMPLE_M3U
from resources.lib.catalog import (IptvOrg, channels_in_group, filter_channels, flag_url,
                                   group_names, search_channels)
from resources.lib.fetcher import FetchError
from resources.lib.m3u import parse_m3u

DATA_DIR = os.path.join(ADDON, "resources", "data")


class FakeFetcher(object):
    def __init__(self, pages):
        self.pages = pages
        self.requested = []

    def get_text(self, url, ttl=None, validate=None):
        self.requested.append(url)
        if url not in self.pages:
            raise FetchError(url)
        text = self.pages[url]
        if validate is not None and not validate(text):
            raise FetchError("unexpected content: " + url)
        return text


def test_urls():
    cat = IptvOrg(FakeFetcher({}), base_url="https://mirror.example/")
    assert cat.playlist_url("countries", "IT") == "https://mirror.example/iptv/countries/it.m3u"
    assert cat.index_url() == "https://mirror.example/iptv/index.m3u"
    assert cat.api_url("countries") == "https://mirror.example/api/countries.json"


def test_countries_from_api_sorted():
    api = [{"name": "Italy", "code": "IT", "languages": ["ita"]},
           {"name": "Åland Islands", "code": "AX", "languages": ["swe"]},
           {"name": "Germany", "code": "DE", "languages": ["deu"]}]
    cat = IptvOrg(FakeFetcher({"https://iptv-org.github.io/api/countries.json": json.dumps(api)}))
    assert [c["code"] for c in cat.countries()] == ["AX", "DE", "IT"]


def test_fallback_to_bundled_data():
    cat = IptvOrg(FakeFetcher({}), data_dir=DATA_DIR)
    countries = cat.countries()
    assert len(countries) > 100
    assert {"IT", "US", "UK"} <= {c["code"] for c in countries}
    assert any(c["id"] == "news" for c in cat.categories())
    langs = cat.languages()
    assert any(l["code"] == "ita" for l in langs)


def test_languages_limited_to_used_ones():
    pages = {
        "https://iptv-org.github.io/api/countries.json": json.dumps([{"name": "Italy", "code": "IT", "languages": ["ita"]}]),
        "https://iptv-org.github.io/api/languages.json": json.dumps([{"code": "ita", "name": "Italian"},
                                                                     {"code": "xxx", "name": "Unused"}]),
    }
    assert IptvOrg(FakeFetcher(pages)).languages() == [{"code": "ita", "name": "Italian"}]


def test_channels_download():
    fetcher = FakeFetcher({"https://iptv-org.github.io/iptv/countries/it.m3u": SAMPLE_M3U})
    assert len(IptvOrg(fetcher).channels("countries", "IT")) == 5


def test_filters_and_search():
    chans = parse_m3u(SAMPLE_M3U)
    assert len(filter_channels(chans, hide_geo_blocked=True)) == 4
    assert len(filter_channels(chans, hide_not_247=True, hide_geo_blocked=True)) == 3
    assert [c.name for c in search_channels(chans, "rai news")] == ["Rai News 24 (720p)"]
    assert [c.name for c in search_channels(chans, "CARTOÒN")] == ['Cartoon "Fun", Channel [Not 24/7]']
    assert search_channels(chans, "   ") == []


def test_groups():
    chans = parse_m3u(SAMPLE_M3U)
    assert group_names(chans) == ["", "Animation", "General", "Kids", "News"]
    assert len(channels_in_group(chans, "News")) == 2
    assert len(channels_in_group(chans, "")) == 1


def test_flag_url():
    assert flag_url("IT") == "https://flagcdn.com/w320/it.png"
    assert flag_url("UK") == "https://flagcdn.com/w320/gb.png"
    assert flag_url("INT") == ""


def test_custom_base_url_falls_back_to_the_standard_one():
    pages = {"https://iptv-org.github.io/iptv/countries/it.m3u": "#EXTM3U\n#EXTINF:-1,A\nhttp://a/1.m3u8\n",
             "https://iptv-org.github.io/api/countries.json": '[{"code": "IT", "name": "Italy"}]'}
    cat = IptvOrg(FakeFetcher(pages), base_url="https://iptv-org.githu.io/")   # typo in the setting
    assert [c.name for c in cat.channels("countries", "IT")] == ["A"]
    assert cat.failed_base_url == "https://iptv-org.githu.io" and cat.base_url == "https://iptv-org.github.io"
    assert [c["code"] for c in IptvOrg(FakeFetcher(pages), base_url="https://typo.example").countries()] == ["IT"]
    with pytest.raises(FetchError):                                   # the standard one fails too: error stays
        IptvOrg(FakeFetcher({}), base_url="https://typo.example").channels("countries", "IT")
