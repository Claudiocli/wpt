# World TV — a Kodi add-on for TV from all over the world

🇮🇹 [Versione italiana](README.it.md)

A video add-on for Kodi (19 Matrix → 21 Omega and later), written in Python 3, for watching **free, publicly available** TV channels from all over the world.

The default channel lists come from the open-source [iptv-org](https://github.com/iptv-org/iptv) project, and you can add **your own M3U playlists** (URLs or local files). The add-on does not host any stream.

## Features

| Menu | What it does |
|---|---|
| **Countries** | ~200 countries with flags; countries with many channels are split by category |
| **Categories** | News, Sports, Movies, Kids, Music, ... |
| **Languages** | only languages actually spoken in some country |
| **Favourites** | "Add to favourites" context menu, reorderable (move up/down) |
| **Recently watched** | the last 50 channels played |
| **Search** | searches all iptv-org channels and your playlists, with search history |
| **My playlists** | up to 3 personal M3U playlists (http/https, local file or `special://`) |
| **Live TV** | creates a channel list and TV guide for Kodi's **TV** section (see below) |

Also:
- **On-disk cache** (configurable duration). If the network is down, the last saved copy is used; if iptv-org is unreachable, the bundled fallback lists are used (`resources/data`).
- **HTTP headers**: understands `#EXTVLCOPT:http-user-agent/http-referrer`, `#KODIPROP` and Kodi's `url|User-Agent=...` syntax.
- **InputStream Adaptive** for HLS (`.m3u8`) and DASH (`.mpd`) when installed (can be turned off).
- **Filters**: hide geo-blocked channels or channels not available 24/7.
- User interface in **English** and **Italian**.

## Installation (from the repository, with automatic updates)

World TV has its own Kodi repository, hosted in this GitHub repository (`repo/` folder): no server needed.

1. In Kodi, enable **Settings → System → Add-ons → Unknown sources**.
2. Download the repository **once**:
   `https://raw.githubusercontent.com/Claudiocli/wpt/refs/heads/claude/kodi-world-tv-plugin-qbx91s/repo/repository.worldtv-1.0.1.zip`
   and install it from **Add-ons → Install from zip file**.
3. **Add-ons → Install from repository → World TV Repository → Video add-ons → World TV → Install**.
4. Recommended: **Install from repository → Kodi Add-on repository → VideoPlayer InputStream → InputStream Adaptive**.

From then on, Kodi installs new versions automatically.

### On an Amazon Fire TV Stick

1. Install **Downloader** (by AFTVnews) from the Appstore.
2. **Fire TV Settings → My Fire TV → Developer options → Install unknown apps → Downloader: ON**
   (no "Developer options"? Go to **My Fire TV → About** and click the device name 7 times).
3. Shorten the repository link above (for example with tinyurl.com) and open it in Downloader. When asked to install, answer **No**: it is a Kodi file, not an Android app.
4. In Kodi: **Install from zip file → Download → `repository.worldtv-1.0.1.zip`**, then continue from step 3 above.
   If Kodi cannot see the Download folder: **Fire TV Settings → Applications → Manage installed applications → Kodi → Permissions → Files and media: Allow**.

### Publishing an update

1. Raise `version` in `plugin.video.worldtv/addon.xml` (e.g. 0.3.0 → 0.3.1) and update `<news>`.
2. Run `python3 tools/build_repo.py` (rebuilds `repo/`; `tests/test_repo.py` fails if you forget).
3. Commit and push. Kodi checks the repository at start-up and periodically.

The repository points to the `claude/kodi-world-tv-plugin-qbx91s` branch. If you move the code to another branch, change the URLs in `repository.worldtv/addon.xml`, raise its version and rebuild.

Single ZIP without the repository: `python3 tools/build_zip.py` creates `dist/plugin.video.worldtv-<version>.zip`.

## Kodi TV section (channels + TV guide)

Kodi only shows channels from a "PVR client" in its **TV** section. World TV sets up **IPTV Simple Client**, Kodi's official add-on for live TV, **automatically**:

1. Open **World TV → Live TV (Kodi TV section)** (or *Settings → Live TV → Set up the TV section automatically*).
2. Answer the confirmations. The add-on:
   - creates `channels.m3u` and `guide.xml`;
   - installs IPTV Simple Client if it is missing;
   - offers to disable the other PVR clients, so only World TV channels are shown;
   - replaces IPTV Simple's configuration with one that reads World TV's files (a backup copy of the old configuration is kept in `userdata/addon_data/pvr.iptvsimple.backup-<date>`), then restarts it.
3. Channels are in **TV → Channels**, the guide in **TV → Guide**.

If old channels are still listed: *Settings → PVR & Live TV → General → Clear data* (Kodi does not let add-ons do this).

Manual set-up, if needed: in **IPTV Simple Client → Configure**, set *General*: Location = **Local path**, M3U playlist = `special://profile/addon_data/plugin.video.worldtv/tv/channels.m3u`; *EPG*: Location = **Local path**, XMLTV = `special://profile/addon_data/plugin.video.worldtv/tv/guide.xml`.

### Italian channel numbers, regions and genres

When Italy is among the TV countries, the TV section looks like Italian digital terrestrial TV:

- **Channel numbers**: 1 Rai 1, 2 Rai 2, 3 Rai 3, 4 Rete 4, 5 Canale 5, 6 Italia 1, 7 La7, 8 TV8, 9 Nove, 20 Mediaset 20, 21 Rai 4 ... Channels without a national number follow from 100.
- **Region**: choose yours (*Settings → Live TV → Choose your region*, also asked the first time). Its local channels get numbers 10-19 and then 71-99, as on a real TV, and their own group (e.g. "Calabria"); local channels of the other regions are hidden (can be turned on).
- **Genre groups**: every channel is also put in the group of its category (Movies, News, Religious, Kids...). *Choose genre lists* adds channels of those genres **from all countries**, limited to the chosen languages (default `ita`): for example Italian-language religious channels from the Vatican or Switzerland.
- Duplicate streams of the same channel are merged (the best one is kept) and technical tags such as "(1080p)" are removed from the names.

The same numbers appear in the add-on under **Countries → Italy → All channels**, and **Countries → Italy → Regions** lists the local channels of each region.

The data (numbers, regions, known local channels, keywords) is in `resources/data/tv/it.json`, generated by `tools/gen_tv_data.py`: edit the tables there and run it again. Local channels not in the tables are recognised by the region or province name in their name (e.g. "Bergamo TV" → Lombardia).

A background service regenerates the files every 12 hours (configurable). In the settings (**Live TV**) you choose:
- **Countries**: codes separated by spaces, e.g. `IT SM VA CH`; favourites are added at the top.
- **TV guide addresses**: one or more XMLTV files (`.gz` too). Default: World TV's own guide (see below), then the Italy guide from epgshare01. Channels are matched to the guide by id or by name ("Rai 1 HD (1080p)" → "rai1"), and the guide is reduced to the listed channels to stay small.

## Own TV guide (GitHub Actions)

`.github/workflows/epg.yml` builds a TV guide every night on GitHub's servers (free, no server of yours) with the open-source [iptv-org/epg](https://github.com/iptv-org/epg) tool:

1. `tools/gen_epg_channels.py` takes every channel of the iptv-org Italian playlist that a listings site knows (RaiPlay, Mediaset Infinity, Sky Guida TV, guida.tv, SuperGuidaTV, tv.blue.ch, ...; `SITES` sets the order);
2. the tool downloads 3 days of programmes; channels that got nothing are tried again with the next site (up to 3 passes), because listings sites break now and then;
3. `tools/check_guide.py` refuses an empty or broken guide (the previous one stays online);
4. the guide is published on the **`epg` branch** (a single commit, replaced every night): `https://raw.githubusercontent.com/Claudiocli/wpt/refs/heads/epg/guide.xml.gz`.

The guide ids are the same as the playlists' `tvg-id`, so channels are matched exactly. World TV reads this guide first and epgshare01 as a fallback. To run it immediately: GitHub → **Actions → TV guide → Run workflow**.

In the TV section, HLS/DASH channels are played through **InputStream Adaptive** when it is installed, which handles unstable streams better than Kodi's default player.

## Daily check (GitHub Actions)

`.github/workflows/health.yml` runs every day (and on demand from **Actions → Daily check → Run workflow**) and tests what the add-on depends on:

- the Italian national channels (1-64): the link the add-on would use must answer, list video segments and really show pictures when ffmpeg plays it for 5 seconds;
- the TV guide on the `epg` branch: enough programmes, and at least 24 hours still ahead;
- the Kodi repository: `addons.xml`, the ZIP and its SHA-256, and that the published version is the one in the code.

The result is the run's summary page. If something that matters is broken (a main channel, the guide or the repository), the run fails (GitHub e-mails you) and **one issue** "Daily check: problems found" is opened and kept up to date; it is closed automatically when everything works again. A channel refused with 403 from the check server (outside Italy) is shown as "blocked", probably geo-blocked, and is not counted as broken. Details and limits: `tools/check_health.py`.

## Protection and security

- **Pay-TV channels hidden**: channels named after pay services (Sky, DAZN, beIN, Canal+, HBO, Eurosport, ...) are hidden by default, also in personal playlists and in the TV section: a free link to them is almost always pirated. Exception: Sky TG24, which is free in Italy. The list is `PAID_PATTERNS` in `resources/lib/catalog.py`.
- **Adult content hidden** by default.
- **Responsible-use notice** to accept on first start.
- **Safe downloads**: size limits, protection against "zip bombs" and XML files with entities (attacks that exhaust memory).
- **Verified repository**: Kodi checks the SHA-256 checksum of every ZIP before installing it.

Both filters are in *Settings → General → Protection*.

## Project layout

```
plugin.video.worldtv/
├── addon.xml                 Kodi metadata (id, version, dependencies)
├── main.py                   plugin entry point
├── service.py                background service entry point
└── resources/
    ├── settings.xml          settings
    ├── language/             translations (generated by tools/gen_strings.py)
    ├── data/                 fallback lists; tv/it.json = Italian numbers and regions
    ├── media/                icon and fanart
    └── lib/
        ├── m3u.py            M3U parser                              (pure Python)
        ├── fetcher.py        download + cache, with safety limits    (pure Python)
        ├── catalog.py        iptv-org source, filters, search        (pure Python)
        ├── storage.py        favourites / recently watched           (pure Python)
        ├── livetv.py         M3U + XMLTV export for the TV section   (pure Python)
        ├── pvrsetup.py       automatic IPTV Simple Client set-up
        ├── localtv.py        channel numbers, regions, genres         (pure Python)
        ├── keys.py           channel name/id normalisation            (pure Python)
        ├── service.py        refreshes the TV files in the background
        └── plugin.py         router and Kodi user interface
repository.worldtv/           Kodi "repository" add-on
repo/                         published Kodi repository (generated by tools/build_repo.py)
tests/                        pytest + fake Kodi modules (tests/kodi_stubs)
tools/                        build ZIP/repository, translations, artwork
```

All the logic lives in modules **with no Kodi dependency**, so you can develop and test on a PC:

```bash
python3 -m pytest -q
```

## Customising

- **Name / id**: change `id` and `name` in `addon.xml`, the folder name, the id in `resources/settings.xml` and in `RunPlugin(plugin://...)`, and `ADDONS` in `tools/build_repo.py`.
- **Texts**: edit the table in `tools/gen_strings.py` and run `python3 tools/gen_strings.py`.
- **Artwork**: replace `resources/media/icon.png` (512×512) and `fanart.jpg` (1920×1080), or edit `tools/make_art.py`.
- **New sources**: add a class next to `IptvOrg` in `catalog.py` that returns lists of `Channel`.
- **Debugging**: enable debug logging in Kodi; messages are prefixed with `[plugin.video.worldtv]`.

## Ideas for next steps

- Automatic check of broken links
- A GitHub Action that rebuilds `repo/` on every push

## Legal notice

The add-on only lists links published by third parties (iptv-org collects freely accessible streams). Availability depends on the broadcasters, and some channels can only be watched in certain countries. Only use personal playlists if you have the right to access that content.

Licence: **GPL-2.0-or-later**, the same as Kodi (see `LICENSE`). The software is provided without any warranty.

## Debug log

If something does not work, open the add-on settings, turn on **Full debug log**, repeat what failed, then press **Show the debug log** (or open *Diagnostics*, which shows its size and path). The log is saved as `debug.log` in the add-on's data folder (`userdata/addon_data/plugin.video.worldtv/`) and mirrored to `kodi.log`. Passwords and tokens in addresses are hidden, but channel addresses are not: look through it before posting it in an issue. Turn it off when done.
