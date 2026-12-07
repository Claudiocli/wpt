#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Generate plugin.video.worldtv/resources/data/tv/it.json

It contains, for Italy:
  - "lcn": the channel numbers of Italian digital terrestrial TV
    (1 Rai 1, 2 Rai 2, ... 5 Canale 5 ...), matched on iptv-org tvg-ids;
  - "regions": the 20 regions, with the local channels known to belong to
    each one and the keywords (region and province names) used to recognise
    local channels that are not listed.

Edit the tables below, then run:   python3 tools/gen_tv_data.py
Province names come from the iptv-org database (subdivisions.csv); pass a
local copy as first argument to work offline.
"""

import csv
import io
import json
import os
import sys
from urllib.request import urlopen

OUT = os.path.join(os.path.dirname(__file__), "..", "plugin.video.worldtv", "resources", "data", "tv", "it.json")
SUBDIVISIONS_URL = "https://raw.githubusercontent.com/iptv-org/database/master/data/subdivisions.csv"

# Italian DTT logical channel numbers (LCN) of national channels.
# 10-19 and 71-99 are local channels: they get the numbers of the chosen region.
LCN = [
    (1, "Rai1.it"), (2, "Rai2.it"), (3, "Rai3.it"), (4, "Rete4.it"), (5, "Canale5.it"),
    (6, "Italia1.it"), (7, "LA7.it"), (8, "TV8.it"), (9, "Nove.it"),
    (20, "20.it"), (21, "Rai4.it"), (22, "Iris.it"), (23, "Rai5.it"), (24, "RaiMovie.it"),
    (25, "RaiPremium.it"), (26, "Cielo.it"), (27, "Twentyseven.it"), (28, "TV2000.it"),
    (29, "La7Cinema.it"), (30, "La5.it"), (31, "RealTime.it"), (32, "QVC.it"),
    (33, "FoodNetwork.it"), (34, "Cine34.it"), (35, "Focus.it"), (36, "RTL1025TV.it"),
    (38, "Giallo.it"), (39, "TopCrime.it"), (40, "Boing.it"), (41, "K2.it"),
    (42, "RaiGulp.it"), (43, "RaiYoyo.it"), (44, "Frisbee.it"), (46, "Cartoonito.it"),
    (47, "Super.it"), (48, "RaiNews24.it"), (49, "Italia2.it"), (50, "SkyTG24.it"),
    (51, "TGCom24.it"), (52, "DMAX.it"), (54, "RaiStoria.it"), (55, "MediasetExtra.it"),
    (56, "HGTV.it"), (57, "RaiScuola.it"), (58, "RaiSport.it"), (59, "MotorTrend.it"),
    (60, "Sportitalia.it"), (64, "SuperTennis.it"),
]

# Numbers given to the local channels of the chosen region, in this order.
LOCAL_NUMBERS = list(range(10, 20)) + list(range(71, 100))

REGIONS = {
    "IT-21": ("Piemonte", ["piemonte"]),
    "IT-23": ("Valle d'Aosta", ["valle d aosta", "aosta", "vallee d aoste"]),
    "IT-25": ("Lombardia", ["lombardia"]),
    "IT-32": ("Trentino-Alto Adige", ["trentino", "alto adige", "sudtirol", "south tyrol", "trento", "bolzano"]),
    "IT-34": ("Veneto", ["veneto", "triveneta"]),
    "IT-36": ("Friuli Venezia Giulia", ["friuli", "venezia giulia"]),
    "IT-42": ("Liguria", ["liguria"]),
    "IT-45": ("Emilia-Romagna", ["emilia", "romagna"]),
    "IT-52": ("Toscana", ["toscana", "maremma"]),
    "IT-55": ("Umbria", ["umbria"]),
    "IT-57": ("Marche", ["marche"]),
    "IT-62": ("Lazio", ["lazio"]),
    "IT-65": ("Abruzzo", ["abruzzo"]),
    "IT-67": ("Molise", ["molise"]),
    "IT-72": ("Campania", ["campania"]),
    "IT-75": ("Puglia", ["puglia"]),
    "IT-77": ("Basilicata", ["basilicata", "lucania"]),
    "IT-78": ("Calabria", ["calabria"]),
    "IT-82": ("Sicilia", ["sicilia"]),
    "IT-88": ("Sardegna", ["sardegna"]),
}

# Local channels whose name does not say where they are from (iptv-org ids).
KNOWN_LOCAL = {
    "IT-21": ["ReteBiellaTV.it", "OndaNovaraTV.it", "Telegranda.it", "PrimAntennaTV.it", "GRPVERATV.it"],
    "IT-25": ["BergamoTV.it", "EliveTVBrescia.it", "EspansioneTV.it", "SuperSix.it", "Telepavia.it",
              "TSNTeleSondrioNews.it", "Telemantova.it", "Antenna2TV.it", "Telenova.it"],
    "IT-32": ["RaiSudtirol.it", "RTTRTrento.it", "TelepaceTrento.it", "AltoAdigeTV.it",
              "PeerTVAltoAdige.it", "PeerTVSouthTyrol.it", "PeerTVSudtirol.it"],
    "IT-34": ["AntennaTre.it", "Reteveneta.it", "TeleArena.it", "TeleChiara.it", "TeleVenezia.it",
              "TV7Triveneta.it", "TVAVicenza.it", "RadioBirikinaTV.it"],
    "IT-36": ["Telefriuli.it", "TeleQuattro.it", "RadioPiterPanTV.it"],
    "IT-42": ["Primocanale.it", "Telenord.it", "EntellaTV.it"],
    "IT-45": ["Teleromagna.it", "Telestense.it", "Teletricolore.it", "TVQuiModena.it", "IcaroTV.it",
              "MadeinBOTV.it", "Teleliberta.it", "RadioBrunoTV.it", "eTvRete7.it"],
    "IT-52": ["TVPrato.it", "tv9Telemaremma.it", "Italia7.it", "TVL.it", "50Canale.it", "RTV38.it"],
    "IT-55": ["UmbriaTV.it"],
    "IT-57": ["FanoTV.it", "eTvMarche.it"],
    "IT-62": ["LazioTV.it", "TeleTusciaSabina2000.it"],
    "IT-65": ["TeleAbruzzo.it", "SuperJTVTeramo.it", "Rete8.it"],
    "IT-67": ["Telemolise.it", "TLTMolise.it"],
    "IT-72": ["KissKissNapoliTV.it", "QuartoCanaleFlegreo.it", "TV7Benevento.it", "LeCronacheTV.it",
              "Canale8.it", "LiraTV.it"],
    "IT-75": ["AntennaSud.it", "AntennaSudExtra.it", "Telefoggia.it", "Canale2Altamura.it",
              "RadioNorbaTV.it", "TeleRama.it", "Canale7.it"],
    "IT-78": ["CalabriaTV.it", "LaCTV.it", "LaCNews24.it", "RTCTelecalabria.it", "EsperiaTV.it",
              "TaurianovaTV.it"],
    "IT-82": ["AntennaSicilia.it", "EtnaEspressoChannel.it", "LaTR3Marsala.it", "PrimaTV.it",
              "RadioTaorminaSicilia.it", "TelePegasoCatania.it", "TeleRadioSciacca.it", "Teleacras.it",
              "Telegela647.it", "Telejato.it", "TeleMistretta.it", "TelesudTrapani.it"],
    "IT-88": ["RadioIglesias.it", "RadioIglesiasSardegna.it", "SuperTVOristano.it", "VideolinaSardegna.it"],
}

# Never treated as local, even if a keyword matches (club or national channels).
NOT_LOCAL = ["LazioStyleChannel.it", "MilanTV.it", "InterTV.it", "RaiItalia.it", "RaiWorldPremium.it",
             "MediasetItalia.it"]


def province_keywords(csv_text):
    """{region code: [province names]} from iptv-org subdivisions.csv."""
    result = {}
    for row in csv.DictReader(io.StringIO(csv_text)):
        if row.get("country") != "IT" or row.get("parent") not in REGIONS:
            continue
        name = row["name"].lower()
        parts = [name] + [p for p in name.replace(" e ", "-").split("-") if p != name]
        for part in parts:
            part = part.strip().replace("'", " ")
            if len(part) > 3:  # skip fragments such as "e"
                result.setdefault(row["parent"], []).append(part)
    return result


def main():
    if len(sys.argv) > 1:
        with open(sys.argv[1], encoding="utf-8") as handle:
            csv_text = handle.read()
    else:
        csv_text = urlopen(SUBDIVISIONS_URL, timeout=30).read().decode("utf-8")
    provinces = province_keywords(csv_text)

    data = {
        "country": "IT",
        "lcn": [{"number": n, "id": i} for n, i in LCN],
        "local_numbers": LOCAL_NUMBERS,
        "not_local": NOT_LOCAL,
        "regions": {},
    }
    for code, (name, words) in sorted(REGIONS.items(), key=lambda r: r[1][0]):
        keywords = sorted(set(words + provinces.get(code, [])))
        data["regions"][code] = {"name": name, "channels": KNOWN_LOCAL.get(code, []), "keywords": keywords}

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=1, sort_keys=True)
        handle.write("\n")
    print("written", os.path.abspath(OUT), "(%d LCN, %d regions)" % (len(LCN), len(data["regions"])))


if __name__ == "__main__":
    main()
