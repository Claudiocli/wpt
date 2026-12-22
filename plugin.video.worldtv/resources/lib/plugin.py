# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Kodi entry point: routing, directory listings and playback."""

import json
import os
import sys
import time
from urllib.parse import parse_qsl, urlencode

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
import xbmcvfs

from .catalog import (IptvOrg, channels_in_group, filter_channels, flag_url,
                      group_names, search_channels)
from . import livetv, localtv, pvrsetup
from . import debuglog, onair, teletext_ui
from .fetcher import Fetcher, FetchError, probe
from .m3u import Channel, encode_headers, parse_m3u
from .storage import ChannelList

CUSTOM_PLAYLISTS = 3
RECENT_LIMIT = 50
SEARCH_HISTORY_LIMIT = 15


def log(message, level=xbmc.LOGINFO):
    debuglog.write(message, level)


def kodi_version():
    try:
        return int(xbmc.getInfoLabel("System.BuildVersion").split(".")[0])
    except (ValueError, IndexError):
        return 19


REPO_PROBE_URL = ("https://raw.githubusercontent.com/Claudiocli/wpt/refs/heads/"
                  "claude/kodi-world-tv-plugin-qbx91s/repo/addons.xml.md5")


class Plugin(object):
    def __init__(self, argv):
        self.base_url = argv[0]
        self.handle = int(argv[1]) if len(argv) > 1 and argv[1].lstrip("-").isdigit() else -1
        query = argv[2] if len(argv) > 2 else ""
        self.params = dict(parse_qsl(query.lstrip("?"), keep_blank_values=True))

        self.addon = xbmcaddon.Addon()
        self.addon_path = xbmcvfs.translatePath(self.addon.getAddonInfo("path"))
        self.profile = xbmcvfs.translatePath(self.addon.getAddonInfo("profile"))
        self.icon = os.path.join(self.addon_path, "resources", "media", "icon.png")
        self.fanart = os.path.join(self.addon_path, "resources", "media", "fanart.jpg")
        self.debug_path = os.path.join(self.profile, "debug.log")
        debuglog.configure(self.debug_path, self.setting_bool("debug_log", False))
        debuglog.debug("--- %s action=%s params=%s | Kodi %s | World TV %s" % (
            self.base_url, self.params.get("action", "root"), self.params,
            xbmc.getInfoLabel("System.BuildVersion"), self.addon.getAddonInfo("version")))

        self.fetcher = Fetcher(
            cache_dir=os.path.join(self.profile, "cache"),
            ttl_seconds=self.setting_int("cache_hours", 12) * 3600,
            user_agent=self.setting_str("user_agent"),
        )
        self.data_dir = os.path.join(self.addon_path, "resources", "data")
        self.catalog = IptvOrg(self.fetcher, base_url=self.setting_str("base_url"), data_dir=self.data_dir)
        self.language = (xbmc.getLanguage(xbmc.ISO_639_1) or "en").lower()
        self.favourites = ChannelList(os.path.join(self.profile, "favourites.json"))
        self.recent = ChannelList(os.path.join(self.profile, "recent.json"), limit=RECENT_LIMIT)

    # -- settings & strings ----------------------------------------------------
    def tr(self, string_id):
        return self.addon.getLocalizedString(string_id)

    def setting_str(self, key, default=""):
        try:
            return self.addon.getSettingString(key) or default
        except Exception:
            return self.addon.getSetting(key) or default

    def setting_bool(self, key, default=False):
        try:
            return self.addon.getSettingBool(key)
        except Exception:
            value = self.addon.getSetting(key)
            return default if value == "" else value.lower() == "true"

    def setting_int(self, key, default=0):
        try:
            return self.addon.getSettingInt(key)
        except Exception:
            try:
                return int(self.addon.getSetting(key))
            except ValueError:
                return default

    # -- url & listitem helpers ------------------------------------------------
    def url_for(self, action, **params):
        params["action"] = action
        return "%s?%s" % (self.base_url, urlencode(params))

    def notify(self, message, icon=None, time_ms=3000):
        xbmcgui.Dialog().notification(self.addon.getAddonInfo("name"), message,
                                      icon or self.icon, time_ms)

    def _set_info(self, item, title, plot=""):
        try:
            tag = item.getVideoInfoTag()
            tag.setTitle(title)
            tag.setPlot(plot)
            tag.setMediaType("video")
        except AttributeError:  # Kodi 19
            item.setInfo("video", {"title": title, "plot": plot, "mediatype": "video"})

    def folder(self, label, url, thumb=None, plot="", context=None):
        item = xbmcgui.ListItem(label=label, offscreen=True)
        art = thumb or self.icon
        item.setArt({"thumb": art, "icon": art, "poster": art, "fanart": self.fanart})
        self._set_info(item, label, plot)
        if context:
            item.addContextMenuItems(context)
        return url, item, True

    def channel_item(self, channel, context_extra=None, label=None):
        item = xbmcgui.ListItem(label=label or channel.name, offscreen=True)
        logo = channel.logo or self.icon
        item.setArt({"thumb": logo, "icon": logo, "poster": logo, "fanart": self.fanart})
        plot = channel.group.replace(";", ", ")
        self._set_info(item, channel.name, plot)
        item.setProperty("IsPlayable", "true")

        payload = json.dumps(channel.to_dict(), separators=(",", ":"))
        context = []
        if self.favourites.contains(channel.url):
            context.append((self.tr(30011), "RunPlugin(%s)" % self.url_for("fav_remove", url=channel.url)))
        else:
            context.append((self.tr(30010), "RunPlugin(%s)" % self.url_for("fav_add", ch=payload)))
        context.extend(context_extra or [])
        item.addContextMenuItems(context)
        return self.url_for("play", ch=payload), item, False

    def end(self, items, content="videos", sort=True, cache=True):
        xbmcplugin.addDirectoryItems(self.handle, items, len(items))
        xbmcplugin.setContent(self.handle, content)
        if sort:
            xbmcplugin.addSortMethod(self.handle, xbmcplugin.SORT_METHOD_LABEL_IGNORE_THE)
        xbmcplugin.addSortMethod(self.handle, xbmcplugin.SORT_METHOD_UNSORTED)
        xbmcplugin.endOfDirectory(self.handle, succeeded=True, cacheToDisc=cache)

    def fail(self, message=None):
        self.notify(message or self.tr(30015), xbmcgui.NOTIFICATION_ERROR, 5000)
        xbmcplugin.endOfDirectory(self.handle, succeeded=False)

    def _filtered(self, channels):
        return filter_channels(channels, **self._filter_options())

    def _filter_options(self):
        return dict(hide_not_247=self.setting_bool("hide_not_247"),
                    hide_geo_blocked=self.setting_bool("hide_geo_blocked"),
                    hide_paid=self.setting_bool("hide_paid", True),
                    hide_adult=self.setting_bool("hide_adult", True))

    def _list_channels(self, channels, sort=True):
        channels = self._filtered(channels)
        if not channels:
            self.notify(self.tr(30014))
        self.end([self.channel_item(c) for c in channels], sort=sort)

    # -- views ---------------------------------------------------------------------
    def root(self):
        menu = [
            (30138, "onair", None),
            (30143, "teletext", None),
            (30000, "countries", "flag"),
            (30001, "categories", None),
            (30002, "languages", None),
            (30003, "favourites", None),
            (30006, "recent", None),
            (30004, "search", None),
            (30005, "custom", None),
            (30028, "tv_setup", None),
            (30052, "diagnostics", None),
        ]
        items = [self.folder(self.tr(label), self.url_for(action)) for label, action, _ in menu
                 if action != "teletext"]
        items.insert(1, self._teletext_item())
        items.append((self.url_for("settings"), self._settings_item(), False))
        self.end(items, content="files", sort=False)

    def _teletext_item(self):
        item = xbmcgui.ListItem(label=self.tr(30143), offscreen=True)
        item.setArt({"thumb": self.icon, "icon": self.icon, "fanart": self.fanart})
        return self.url_for("teletext"), item, False

    def _settings_item(self):
        item = xbmcgui.ListItem(label=self.tr(30007), offscreen=True)
        item.setArt({"thumb": self.icon, "icon": self.icon, "fanart": self.fanart})
        return item

    def countries(self):
        items = []
        for country in self.catalog.countries():
            url = self.url_for("list", kind="countries", code=country["code"], title=country["name"])
            items.append(self.folder(country["name"], url, thumb=flag_url(country["code"])))
        if not items:
            return self.fail()
        self.end(items, content="files")

    def categories(self):
        items = [self.folder(c["name"], self.url_for("list", kind="categories", code=c["id"], title=c["name"]))
                 for c in self.catalog.categories()]
        if not items:
            return self.fail()
        self.end(items, content="files")

    def languages(self):
        items = [self.folder(l["name"], self.url_for("list", kind="languages", code=l["code"], title=l["name"]))
                 for l in self.catalog.languages()]
        if not items:
            return self.fail()
        self.end(items, content="files")

    def list(self):
        kind, code = self.params.get("kind", "countries"), self.params.get("code", "")
        group = self.params.get("group")
        try:
            channels = self.catalog.channels(kind, code)
        except FetchError as exc:
            log(exc, xbmc.LOGWARNING)
            return self.fail()
        self._grouped_listing(channels, group, dict(kind=kind, code=code))

    def _grouped_listing(self, channels, group, base_params):
        """Show category sub-folders when enabled and useful, else the channels."""
        if group is not None:
            return self._list_channels(channels_in_group(channels, group))
        channels = self._filtered(channels)
        groups = group_names(channels)
        country_tv = self._country_tv(base_params)
        if not self.setting_bool("group_by_category", True) or len(groups) < 2 or len(channels) < 20:
            if country_tv:
                return self._numbered_listing(channels, country_tv)
            return self._list_channels(channels)
        action = base_params.pop("action", "list")
        items = [self.folder("[B]%s[/B] (%d)" % (self.tr(30008), len(channels)),
                             self.url_for(action, group_all="1", **base_params))]
        if country_tv:
            items.append(self.folder("[B]%s[/B]" % self.tr(30047),
                                     self.url_for("regions", code=country_tv.country)))
        for name in groups:
            count = len(channels_in_group(channels, name))
            label = "%s (%d)" % (name or self.tr(30009), count)
            items.append(self.folder(label, self.url_for(action, group=name, **base_params)))
        self.end(items, content="files", sort=False)

    # -- national numbering and regions (resources/data/tv/<country>.json) -------------
    def _country_tv(self, params):
        if params.get("kind", "countries") != "countries" or params.get("action") == "custom_list":
            return None
        return localtv.CountryTV.load(self.data_dir, params.get("code", ""))

    def _region_for(self, country):
        region = self.setting_str("tv_region")
        return region if region.upper().startswith(country.upper() + "-") else None

    def _numbered_listing(self, channels, country_tv, region=None, only_region=False):
        """'1 - Rai 1', '2 - Rai 2'... as on the country's digital terrestrial TV."""
        region = region or self._region_for(country_tv.country)
        other = self.setting_bool("tv_other_regions", False)
        channels = localtv.dedupe(channels)
        if only_region:
            channels = [c for c in channels if country_tv.region_of(c) == region]
        else:
            channels = [c for c in channels if country_tv.keep(c, region, other)]
        rows = localtv.numbered(channels, country_tv, region)
        if not rows:
            self.notify(self.tr(30014))
        self.end([self.channel_item(c, label="%d - %s" % (n, c.name)) for n, c in rows], sort=False)

    def regions(self):
        code = self.params.get("code", "")
        country_tv = localtv.CountryTV.load(self.data_dir, code)
        if not country_tv:
            return self.fail(self.tr(30014))
        current = self.setting_str("tv_region")
        items = []
        for region, name in country_tv.regions():
            label = "[B]%s[/B]" % name if region == current else name
            items.append(self.folder(label, self.url_for("region_list", code=code, region=region)))
        self.end(items, content="files", sort=False)

    def region_list(self):
        code, region = self.params.get("code", ""), self.params.get("region", "")
        country_tv = localtv.CountryTV.load(self.data_dir, code)
        try:
            channels = self._filtered(self.catalog.channels("countries", code))
        except FetchError as exc:
            log(exc, xbmc.LOGWARNING)
            return self.fail()
        self._numbered_listing(channels, country_tv, region=region, only_region=True)

    # -- choices for the TV section (lists are easier than typing codes) ------------
    def choose_region(self, refresh=True):
        country_tv = localtv.CountryTV.load(self.data_dir, "IT")
        regions = country_tv.regions()
        options = [self.tr(30046)] + [name for _, name in regions]
        codes = ["none"] + [code for code, _ in regions]
        current = self.setting_str("tv_region")
        choice = xbmcgui.Dialog().select(self.tr(30045), options,
                                         preselect=codes.index(current) if current in codes else 0)
        if choice < 0:
            return False
        self.addon.setSetting("tv_region", codes[choice])
        if refresh:
            self._after_tv_change()
        return True

    def choose_countries(self):
        countries = self.catalog.countries()
        current = set(c.upper() for c in livetv.parse_list(self.setting_str("tv_countries", "IT")))
        chosen = xbmcgui.Dialog().multiselect(
            self.tr(30048), [c["name"] for c in countries],
            preselect=[i for i, c in enumerate(countries) if c["code"] in current])
        if chosen is None:
            return
        self.addon.setSetting("tv_countries", " ".join(countries[i]["code"] for i in chosen))
        self._after_tv_change()

    def choose_genres(self):
        categories = [c for c in self.catalog.categories() if c["id"] != "xxx"]
        current = set(livetv.parse_list(self.setting_str("tv_genres", "movies documentary religious")))
        chosen = xbmcgui.Dialog().multiselect(
            self.tr(30049), [localtv.category_name(c["id"], self.language) for c in categories],
            preselect=[i for i, c in enumerate(categories) if c["id"] in current])
        if chosen is None:
            return
        self.addon.setSetting("tv_genres", " ".join(categories[i]["id"] for i in chosen))
        self._after_tv_change()

    def _after_tv_change(self):
        """Rebuild the TV files and make IPTV Simple Client load them now."""
        if not self.setting_bool("tv_enabled"):
            return
        self.tv_export()
        if pvrsetup.PVR_ID in [i for i, _ in pvrsetup.enabled_pvr_clients(xbmc)]:
            pvrsetup.set_enabled(xbmc, pvrsetup.PVR_ID, False)
            xbmc.sleep(1000)
            pvrsetup.set_enabled(xbmc, pvrsetup.PVR_ID, True)
            self.notify(self.tr(30051))

    # -- diagnostics: one screen with everything needed to understand a problem --------
    def diagnostics(self):
        lines = ["[B]Kodi[/B] %s - World TV %s" % (xbmc.getInfoLabel("System.BuildVersion"),
                                                     self.addon.getAddonInfo("version"))]
        try:
            clients = pvrsetup.enabled_pvr_clients(xbmc)
            lines.append("[B]PVR attivi / enabled:[/B] %s" % (", ".join(i for i, _ in clients) or "-"))
        except Exception as exc:
            lines.append("PVR: %s" % exc)
        lines.append("[B]Debug log:[/B] %s, %d KB (%s)" % ("ON" if debuglog.enabled() else "OFF",
                                                       debuglog.size(self.debug_path) // 1024, self.debug_path))
        lines.append("[B]IPTV Simple installato / installed:[/B] %s" % bool(
            xbmc.getCondVisibility("System.HasAddon(%s)" % pvrsetup.PVR_ID)))
        configs = pvrsetup.read_instance_settings(self.pvr_data_dir)
        if not configs:
            lines.append("[B]IPTV Simple config:[/B] - (%s)" % self.pvr_data_dir)
        for name, values in configs.items():
            shown = dict((k, values.get(k)) for k in ("ERROR", "kodi_addon_instance_enabled", "m3uPathType",
                                                         "m3uPath", "m3uUrl", "epgPathType", "epgPath", "epgUrl")
                         if values.get(k) not in (None, ""))
            lines.append("[B]%s:[/B] %s" % (name, shown))
        for file_name in ("channels.m3u", "guide.xml"):
            path = os.path.join(self.tv_dir, file_name)
            if os.path.isfile(path):
                with open(path, "rb") as handle:
                    data = handle.read()
                count = data.count(b"#EXTINF") if file_name.endswith(".m3u") else data.count(b"<programme")
                lines.append("[B]%s:[/B] %d KB, %d %s" % (file_name, len(data) // 1024, count,
                                                         "canali" if file_name.endswith(".m3u") else "programmi"))
            else:
                lines.append("[B]%s:[/B] -" % file_name)
        last = livetv.last_export_time(self.tv_dir)
        lines.append("[B]Ultimo aggiornamento / last export:[/B] %s" % (
            time.strftime("%Y-%m-%d %H:%M", time.localtime(last)) if last else "-"))
        lines.append("[B]TV:[/B] countries=%s region=%s genres=%s" % (
            self.setting_str("tv_countries", "IT"), self.setting_str("tv_region") or "-",
            self.setting_str("tv_genres", "movies documentary religious")))
        lines.append("[B]InputStream Adaptive TV:[/B] %s (installed: %s)" % (
            self.setting_bool("tv_use_isa", False),
            bool(xbmc.getCondVisibility("System.HasAddon(inputstream.adaptive)"))))
        custom = self.setting_str("base_url")
        if custom and custom.rstrip("/") != "https://iptv-org.github.io":
            lines.append("[B]ATTENZIONE / WARNING:[/B] indirizzo base modificato / custom base address: %s "
                         "(Impostazioni avanzate / Advanced settings)" % custom)
        lines.append("[B]Rete / Network:[/B]")
        for label, address in (("iptv-org.github.io", "https://iptv-org.github.io/iptv/countries/it.m3u"),
                               ("raw.githubusercontent.com", REPO_PROBE_URL)):
            lines.append("%s: %s" % (label, probe(address)))
        lines.append("[B]Errori ultimo aggiornamento / last export errors:[/B]")
        lines.extend(livetv.last_errors(self.tv_dir) or ["-"])
        lines.append("[B]Prova passo-passo / step by step:[/B]")
        try:
            lines.extend(livetv.self_test(self.catalog, self.fetcher, "IT", self._filter_options(), self.data_dir))
        except Exception as exc:
            lines.append("self-test: %s %s" % (type(exc).__name__, exc))
        problems = pvrsetup.log_problems(os.path.join(xbmcvfs.translatePath("special://logpath"), "kodi.log"))
        lines.append("")
        lines.append("[B]Log (errori PVR / PVR errors):[/B]")
        lines.extend(problems or ["-"])
        xbmcgui.Dialog().textviewer(self.tr(30052), "[CR]".join(lines))
        if self.handle >= 0:
            xbmcplugin.endOfDirectory(self.handle, succeeded=False)

    # -- on air now ------------------------------------------------------------------
    def onair_view(self):
        index = onair.load_index(os.path.join(self.tv_dir, "onair.json"))
        if not index or not index["channels"]:
            xbmcgui.Dialog().ok(self.tr(30138), self.tr(30139))
            return xbmcplugin.endOfDirectory(self.handle, succeeded=False)
        now = int(time.time())
        items = []
        for entry in index["channels"]:
            channel = Channel.from_dict(entry["channel"])
            current, following = onair.now_next(entry.get("programmes") or [], now)
            title = "[B]%s[/B]  %s" % (entry["number"], channel.name)
            plot = []
            if current:
                done = onair.percent(current, now)
                title += "   [COLOR yellow]%s %s[/COLOR]" % (onair.clock(current[0]), current[2])
                plot.append("[B]%s[/B]  %s-%s  %s (%d%%)" % (self.tr(30140), onair.clock(current[0]),
                                                            onair.clock(current[1]), current[2], done))
                if current[3]:
                    plot.append(current[3])
            elif following is None:
                title += "   [COLOR gray]%s[/COLOR]" % self.tr(30142)
                plot.append(self.tr(30142))
            if following:
                if not current:
                    title += "   [COLOR gray]%s %s[/COLOR]" % (onair.clock(following[0]), following[2])
                plot.append("[B]%s[/B]  %s  %s" % (self.tr(30141), onair.clock(following[0]), following[2]))
            url, item, is_folder = self.channel_item(channel, label=title)
            self._set_info(item, channel.name, "[CR]".join(plot))
            items.append((url, item, is_folder))
        self.end(items, content="videos", sort=False, cache=False)

    def teletext_view(self):
        path = os.path.join(self.tv_dir, "onair.json")
        index = onair.load_index(path)
        debuglog.debug("teletext: index %s, %s channels" % (path, len(index["channels"]) if index else "no"))
        if not index or not index["channels"]:
            xbmcgui.Dialog().ok(self.tr(30138), self.tr(30139))
            return xbmcplugin.endOfDirectory(self.handle, succeeded=False)

        def play(entry):
            payload = json.dumps(entry["channel"], separators=(",", ":"))
            xbmc.executebuiltin("PlayMedia(%s)" % self.url_for("play", ch=payload))

        footer = [self.tr(code) for code in (30144, 30145, 30146, 30147)]
        texture = teletext_ui.texture_path(self.addon_path)
        debuglog.debug("teletext: texture %s exists=%s" % (texture, os.path.isfile(texture)))
        try:
            window = teletext_ui.TeletextWindow(index["channels"], play, texture, self.tr(30138).upper(), footer)
            debuglog.debug("teletext: window built, opening")
            window.doModal()
            debuglog.debug("teletext: window closed")
            del window
        except Exception as exc:
            debuglog.exception("teletext window failed: %s" % exc)
            xbmcgui.Dialog().ok(self.tr(30143), "%s[CR]%s" % (exc, self.tr(30153)))
        xbmcplugin.endOfDirectory(self.handle, succeeded=False)

    # -- debug log ----------------------------------------------------------------------
    def debug_view(self):
        lines = debuglog.tail(self.debug_path, 300)
        if not lines:
            xbmcgui.Dialog().ok(self.tr(30149), self.tr(30152))
        else:
            xbmcgui.Dialog().textviewer("%s (%s)" % (self.tr(30149), self.debug_path), "\n".join(lines))

    def debug_clear(self):
        debuglog.clear(self.debug_path)
        self.notify(self.tr(30151))

    # -- favourites / recent -----------------------------------------------------
    def favourites_view(self):
        channels = self.favourites.load()
        items = []
        for channel in channels:
            extra = [
                (self.tr(30020), "RunPlugin(%s)" % self.url_for("fav_move", url=channel.url, offset="-1")),
                (self.tr(30021), "RunPlugin(%s)" % self.url_for("fav_move", url=channel.url, offset="1")),
            ]
            items.append(self.channel_item(channel, extra))
        self.end(items, sort=False, cache=False)

    def fav_add(self):
        channel = Channel.from_dict(json.loads(self.params["ch"]))
        self.favourites.add(channel)
        self.notify(self.tr(30012), channel.logo or None)
        xbmc.executebuiltin("Container.Refresh")

    def fav_remove(self):
        self.favourites.remove(self.params["url"])
        self.notify(self.tr(30013))
        xbmc.executebuiltin("Container.Refresh")

    def fav_move(self):
        self.favourites.move(self.params["url"], int(self.params.get("offset", "0")))
        xbmc.executebuiltin("Container.Refresh")

    def recent_view(self):
        url, clear_item, _ = self.folder("[I]%s[/I]" % self.tr(30019), self.url_for("recent_clear"))
        items = [(url, clear_item, False)] if self.recent.load() else []
        items.extend(self.channel_item(c) for c in self.recent.load())
        self.end(items, sort=False, cache=False)

    def recent_clear(self):
        self.recent.clear()
        xbmc.executebuiltin("Container.Refresh")

    # -- search ----------------------------------------------------------------------
    def _search_history(self):
        path = os.path.join(self.profile, "search_history.json")
        try:
            with open(path, "r", encoding="utf-8") as handle:
                return path, json.load(handle)
        except (IOError, OSError, ValueError):
            return path, []

    def _remember_query(self, query):
        path, history = self._search_history()
        history = [query] + [q for q in history if q.lower() != query.lower()]
        if not os.path.isdir(self.profile):
            os.makedirs(self.profile)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(history[:SEARCH_HISTORY_LIMIT], handle, ensure_ascii=False)

    def search(self):
        query = self.params.get("q")
        if query is None:
            # menu: new search + history
            items = [self.folder("[B]%s[/B]" % self.tr(30024), self.url_for("search", q=""))]
            _, history = self._search_history()
            items.extend(self.folder(q, self.url_for("search", q=q)) for q in history)
            return self.end(items, content="files", sort=False, cache=False)

        if not query:
            query = xbmcgui.Dialog().input(self.tr(30016), type=xbmcgui.INPUT_ALPHANUM)
            if not query:
                return xbmcplugin.endOfDirectory(self.handle, succeeded=False)
        self._remember_query(query)

        progress = xbmcgui.DialogProgressBG()
        progress.create(self.addon.getAddonInfo("name"), self.tr(30027))
        try:
            channels = self.catalog.all_channels()
            channels.extend(self._all_custom_channels())
        except FetchError as exc:
            log(exc, xbmc.LOGWARNING)
            return self.fail()
        finally:
            progress.close()
        self._list_channels(search_channels(channels, query))

    # -- custom playlists ----------------------------------------------------------
    def _custom_playlists(self):
        result = []
        for index in range(1, CUSTOM_PLAYLISTS + 1):
            url = self.setting_str("custom_url_%d" % index).strip()
            if url:
                name = self.setting_str("custom_name_%d" % index).strip() or "Playlist %d" % index
                if url.startswith("special://"):
                    url = xbmcvfs.translatePath(url)
                result.append((index, name, url))
        return result

    def _all_custom_channels(self):
        channels = []
        for _, _, url in self._custom_playlists():
            try:
                channels.extend(parse_m3u(self.fetcher.get_text(url)))
            except FetchError as exc:
                log(exc, xbmc.LOGWARNING)
        return channels

    def custom(self):
        playlists = self._custom_playlists()
        if not playlists:
            self.notify(self.tr(30022))
            xbmcplugin.endOfDirectory(self.handle, succeeded=False)
            return self.addon.openSettings()
        items = [self.folder(name, self.url_for("custom_list", idx=str(index))) for index, name, _ in playlists]
        self.end(items, content="files", sort=False)

    def custom_list(self):
        index = int(self.params.get("idx", "0"))
        playlists = dict((i, url) for i, _, url in self._custom_playlists())
        if index not in playlists:
            return self.fail(self.tr(30014))
        try:
            channels = parse_m3u(self.fetcher.get_text(playlists[index]))
        except FetchError as exc:
            log(exc, xbmc.LOGWARNING)
            return self.fail()
        self._grouped_listing(channels, self.params.get("group"),
                              dict(action="custom_list", idx=str(index)))

    # -- playback ---------------------------------------------------------------------
    def _use_isa(self, channel):
        if not self.setting_bool("use_isa", True):
            return None
        url = channel.url.lower().split("?")[0]
        if ".m3u8" in url:
            manifest = "hls"
        elif url.endswith(".mpd"):
            manifest = "mpd"
        else:
            return None
        if not xbmc.getCondVisibility("System.HasAddon(inputstream.adaptive)"):
            return None
        return manifest

    def build_playable(self, channel):
        item = xbmcgui.ListItem(label=channel.name, offscreen=True)
        logo = channel.logo or self.icon
        item.setArt({"thumb": logo, "icon": logo, "fanart": self.fanart})
        self._set_info(item, channel.name, channel.group.replace(";", ", "))

        manifest = self._use_isa(channel)
        if manifest:
            item.setPath(channel.url)
            item.setProperty("inputstream", "inputstream.adaptive")
            if kodi_version() < 21:
                item.setProperty("inputstream.adaptive.manifest_type", manifest)
            if channel.headers:
                headers = encode_headers(channel.headers)
                item.setProperty("inputstream.adaptive.manifest_headers", headers)
                item.setProperty("inputstream.adaptive.stream_headers", headers)
            item.setMimeType("application/vnd.apple.mpegurl" if manifest == "hls" else "application/dash+xml")
        else:
            item.setPath(channel.kodi_url())
        item.setContentLookup(False)
        for key, value in channel.props.items():
            item.setProperty(key, value)
        return item

    def play(self):
        channel = Channel.from_dict(json.loads(self.params["ch"]))
        log("Playing %s -> %s" % (channel.name, channel.url))
        try:
            self.recent.add(channel, front=True)
        except (IOError, OSError) as exc:
            log("Cannot update recent list: %s" % exc, xbmc.LOGWARNING)
        xbmcplugin.setResolvedUrl(self.handle, True, self.build_playable(channel))

    # -- misc --------------------------------------------------------------------------
    def clear_cache(self):
        self.fetcher.clear()
        self.notify(self.tr(30017))

    def settings(self):
        self.addon.openSettings()

    # -- live TV (Kodi "TV" section through IPTV Simple Client) ------------------------
    @property
    def tv_dir(self):
        return os.path.join(self.profile, "tv")

    def tv_export(self, silent=False):
        progress = None
        if not silent:
            progress = xbmcgui.DialogProgressBG()
            progress.create(self.addon.getAddonInfo("name"), self.tr(30029))
        try:
            result = livetv.export(
                self.catalog, self.fetcher, self.tv_dir,
                countries=livetv.parse_list(self.setting_str("tv_countries", "IT")),
                favourites=self.favourites.load() if self.setting_bool("tv_favourites", True) else [],
                favourites_group=self.tr(30003),
                epg_urls=livetv.parse_list(self.setting_str("tv_epg_urls")),
                filters=self._filter_options(),
                data_dir=self.data_dir,
                region=self.setting_str("tv_region") if self.setting_str("tv_region") != "none" else None,
                other_regions=self.setting_bool("tv_other_regions", False),
                genres=livetv.parse_list(self.setting_str("tv_genres", "movies documentary religious")),
                genre_languages=livetv.parse_list(self.setting_str("tv_genre_languages", "ita")),
                language=self.language,
                numbering=self.setting_bool("tv_numbering", True),
                adaptive_kodi=kodi_version() if self.setting_bool("tv_use_isa", False) and xbmc.getCondVisibility(
                    "System.HasAddon(inputstream.adaptive)") else None,
                progress=(lambda pct, msg: progress.update(pct, message=msg)) if progress else None,
            )
        finally:
            if progress:
                progress.close()
        log("Live TV export: %r" % result)
        if not silent:
            if result.channels == 0:
                xbmcgui.Dialog().ok(self.addon.getAddonInfo("name"), self.tr(30137))
            elif result.errors:
                self.notify(self.tr(30035), xbmcgui.NOTIFICATION_WARNING, 5000)
            self.notify(self.tr(30030) % (result.channels, result.with_guide), time_ms=5000)
        return result

    def tv_auto_refresh(self):
        """Called periodically by the background service."""
        if not self.setting_bool("tv_enabled"):
            return None
        max_age = max(1, self.setting_int("tv_refresh_hours", 12)) * 3600
        if livetv.last_export_time(self.tv_dir) + max_age > time.time():
            return None
        return self.tv_export(silent=True)

    @property
    def pvr_data_dir(self):
        """userdata/addon_data/pvr.iptvsimple (next to our own profile folder)."""
        return os.path.join(os.path.dirname(self.profile.rstrip("/\\")), pvrsetup.PVR_ID)

    def tv_setup(self):
        """Menu entry: create the files and set up IPTV Simple Client automatically."""
        self.addon.setSetting("tv_enabled", "true")
        countries = [c.upper() for c in livetv.parse_list(self.setting_str("tv_countries", "IT"))]
        if "IT" in countries and not self.setting_str("tv_region"):
            self.choose_region(refresh=False)  # asked once; "none" is a valid answer
        self.tv_export()
        name = self.addon.getAddonInfo("name")
        dialog = xbmcgui.Dialog()
        try:
            done = self.pvr_autosetup(dialog)
        except Exception as exc:  # never leave the user without instructions
            log("Automatic TV setup failed: %s" % exc, xbmc.LOGERROR)
            done = False
        if done:
            dialog.ok(name, self.tr(30043))
        else:
            self.notify(self.tr(30044), xbmcgui.NOTIFICATION_WARNING, 5000)
            base = "special://profile/addon_data/%s/tv/" % self.addon.getAddonInfo("id")
            dialog.textviewer(self.tr(30033), self.tr(30034).format(
                m3u=base + "channels.m3u", epg=base + "guide.xml",
                hours=self.setting_int("tv_refresh_hours", 12)))
        if self.handle >= 0:
            xbmcplugin.endOfDirectory(self.handle, succeeded=False)

    def pvr_autosetup(self, dialog):
        """Returns True when IPTV Simple Client has been configured."""
        name = self.addon.getAddonInfo("name")
        has_pvr = "System.HasAddon(%s)" % pvrsetup.PVR_ID

        # 1. install IPTV Simple Client
        if not xbmc.getCondVisibility(has_pvr):
            if not dialog.yesno(name, self.tr(30031)):
                return False
            xbmc.executebuiltin("InstallAddon(%s)" % pvrsetup.PVR_ID, True)
            if not xbmc.getCondVisibility(has_pvr):
                return False

        # 2. other PVR clients would add their own (old) channels
        others = [(i, n) for i, n in pvrsetup.enabled_pvr_clients(xbmc) if i != pvrsetup.PVR_ID]
        if others and dialog.yesno(name, self.tr(30041).format(
                names="[CR]".join("- " + n for _, n in others))):
            for addon_id, addon_name in others:
                log("Disabling PVR client %s" % addon_id)
                pvrsetup.set_enabled(xbmc, addon_id, False)

        # 3. replace IPTV Simple's configuration (a backup copy is kept)
        if not dialog.yesno(name, self.tr(30042)):
            return False
        base = "special://profile/addon_data/%s/tv/" % self.addon.getAddonInfo("id")
        m3u, epg = base + "channels.m3u", base + "guide.xml"
        if kodi_version() >= 20:
            pvrsetup.set_enabled(xbmc, pvrsetup.PVR_ID, False)
            xbmc.sleep(1000)
            backup = pvrsetup.write_instance_settings(
                self.pvr_data_dir, pvrsetup.build_instance_settings(name, m3u, epg))
            log("IPTV Simple configured, backup: %s" % backup)
        else:  # Kodi 19: plain add-on settings
            pvr = xbmcaddon.Addon(pvrsetup.PVR_ID)
            for key, value in pvrsetup.pvr_settings(m3u, epg):
                pvr.setSetting(key, value)
            pvrsetup.set_enabled(xbmc, pvrsetup.PVR_ID, False)
            xbmc.sleep(1000)

        # 4. start it again: it loads the new channel list and guide
        return pvrsetup.set_enabled(xbmc, pvrsetup.PVR_ID, True)

    # -- router -------------------------------------------------------------------------
    def _accept_disclaimer(self):
        """Show the responsible-use notice once; False if the user declines."""
        flag = os.path.join(self.profile, "disclaimer_accepted")
        if os.path.isfile(flag):
            return True
        accepted = xbmcgui.Dialog().yesno(self.tr(30036), self.tr(30037),
                                          nolabel=self.tr(30039), yeslabel=self.tr(30038))
        if accepted:
            if not os.path.isdir(self.profile):
                os.makedirs(self.profile)
            with open(flag, "w") as handle:
                handle.write("1")
        return accepted

    def run(self):
        action = self.params.get("action", "root")
        if action == "root" and not self._accept_disclaimer():
            return xbmcplugin.endOfDirectory(self.handle, succeeded=False)
        if self.params.get("group_all") and action in ("list", "custom_list"):
            self.params.pop("group", None)
            return self._list_all_ungrouped(action)
        routes = {
            "root": self.root,
            "countries": self.countries,
            "categories": self.categories,
            "languages": self.languages,
            "list": self.list,
            "favourites": self.favourites_view,
            "fav_add": self.fav_add,
            "fav_remove": self.fav_remove,
            "fav_move": self.fav_move,
            "recent": self.recent_view,
            "recent_clear": self.recent_clear,
            "search": self.search,
            "custom": self.custom,
            "custom_list": self.custom_list,
            "play": self.play,
            "clear_cache": self.clear_cache,
            "settings": self.settings,
            "tv_setup": self.tv_setup,
            "diagnostics": self.diagnostics,
            "onair": self.onair_view,
            "debug_view": self.debug_view,
            "debug_clear": self.debug_clear,
            "teletext": self.teletext_view,
            "regions": self.regions,
            "region_list": self.region_list,
            "choose_region": self.choose_region,
            "choose_countries": self.choose_countries,
            "choose_genres": self.choose_genres,
            "tv_export": self.tv_export,
        }
        handler = routes.get(action)
        if handler is None:
            log("Unknown action %r" % action, xbmc.LOGERROR)
            return self.fail(self.tr(30014))
        try:
            return handler()
        except Exception as exc:  # leave a traceback in the log instead of a silent failure
            debuglog.exception("Action %r failed: %s" % (action, exc))
            self.notify("%s: %s" % (self.tr(30015), exc), xbmcgui.NOTIFICATION_ERROR, 6000)
            try:
                xbmcplugin.endOfDirectory(self.handle, succeeded=False)
            except Exception:
                pass

    def _list_all_ungrouped(self, action):
        try:
            if action == "custom_list":
                playlists = dict((i, url) for i, _, url in self._custom_playlists())
                channels = parse_m3u(self.fetcher.get_text(playlists[int(self.params.get("idx", "0"))]))
            else:
                channels = self.catalog.channels(self.params.get("kind", "countries"),
                                                 self.params.get("code", ""))
        except (FetchError, KeyError, ValueError) as exc:
            log(exc, xbmc.LOGWARNING)
            return self.fail()
        country_tv = self._country_tv(self.params) if action == "list" else None
        if country_tv:
            return self._numbered_listing(self._filtered(channels), country_tv)
        self._list_channels(channels)


def run(argv=None):
    Plugin(argv or sys.argv).run()
