import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.join(os.path.dirname(HERE), "plugin.video.worldtv")
sys.path.insert(0, os.path.join(HERE, "kodi_stubs"))
sys.path.insert(0, ADDON)

SAMPLE_M3U = """#EXTM3U x-tvg-url="https://example.org/epg.xml"
#EXTINF:-1 tvg-id="Rai1.it@SD" tvg-logo="https://example.org/rai1.png" group-title="General",Rai 1 (1080p) [Geo-blocked]
https://example.org/rai1/index.m3u8
#EXTINF:-1 tvg-id="RaiNews24.it@SD" tvg-logo="https://example.org/news.png" group-title="News",Rai News 24 (720p)
#EXTVLCOPT:http-user-agent=Mozilla/5.0 Test
#EXTVLCOPT:http-referrer=https://www.example.org/
https://example.org/news/playlist.m3u8?token=1
#EXTINF:-1 tvg-id="" group-title="Kids;Animation",Cartoon "Fun", Channel [Not 24/7]
http://example.org/kids.ts
#EXTINF:-1 tvg-name="Name From Attr" group-title="News",
#KODIPROP:inputstream.adaptive.license_type=clearkey
https://example.org/dash/manifest.mpd|User-Agent=Kodi&Referer=https%3A%2F%2Fref.example%2F
https://example.org/bare-url.m3u8
"""
