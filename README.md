# World TV — add-on Kodi per la TV di tutto il mondo

Add-on video per Kodi (19 Matrix → 21 Omega e successivi), scritto in Python 3, per guardare i canali TV **gratuiti e pubblicamente disponibili** di tutto il mondo.

Le liste predefinite arrivano dal progetto open source [iptv-org](https://github.com/iptv-org/iptv); in più puoi aggiungere **le tue playlist M3U** (URL o file locali). L'add-on non ospita alcuno stream.

## Funzioni

| Menu | Cosa fa |
|---|---|
| **Paesi** | ~200 Paesi con bandiera; i Paesi con molti canali sono divisi per categoria |
| **Categorie** | News, Sport, Film, Bambini, Musica, ... |
| **Lingue** | solo le lingue parlate davvero in qualche Paese |
| **Preferiti** | menu contestuale "Aggiungi ai preferiti", riordinabili (sposta su/giù) |
| **Visti di recente** | ultimi 50 canali avviati |
| **Cerca** | cerca in tutti i canali iptv-org e nelle tue playlist, con cronologia delle ricerche |
| **Le mie playlist** | fino a 3 playlist M3U personali (http/https, file locale o `special://`) |

Inoltre:
- **Cache su disco** (durata configurabile). Se la rete cade, usa l'ultima copia salvata; se iptv-org non è raggiungibile, usa le liste di riserva incluse (`resources/data`).
- **Header HTTP**: legge `#EXTVLCOPT:http-user-agent/http-referrer`, `#KODIPROP` e la sintassi Kodi `url|User-Agent=...`.
- **InputStream Adaptive** per HLS (`.m3u8`) e DASH (`.mpd`), se installato (si può disattivare).
- **Filtri**: nascondi i canali geo-bloccati o non disponibili 24/7.
- Interfaccia in **italiano** e **inglese**.

## Installazione

```bash
python3 tools/build_zip.py        # crea dist/plugin.video.worldtv-<versione>.zip
```
In Kodi: *Impostazioni → Sistema → Add-on → abilita "Sorgenti sconosciute"*, poi *Add-on → Installa da file zip* e scegli lo ZIP.
Consigliato: installa anche **InputStream Adaptive** (*Add-on → Installa da repository → Kodi Add-on repository → VideoPlayer InputStream*).

## Struttura

```
plugin.video.worldtv/
├── addon.xml                 metadati Kodi (id, versione, dipendenze)
├── main.py                   punto d'ingresso
└── resources/
    ├── settings.xml          impostazioni
    ├── language/             traduzioni (generate da tools/gen_strings.py)
    ├── data/                 liste di riserva (Paesi, categorie, lingue)
    ├── media/                icona e fanart
    └── lib/
        ├── m3u.py            parser M3U            (Python puro)
        ├── fetcher.py        download + cache      (Python puro)
        ├── catalog.py        sorgente iptv-org, filtri, ricerca (Python puro)
        ├── storage.py        preferiti / recenti   (Python puro)
        └── plugin.py         router e interfaccia Kodi
tests/                        pytest + finti moduli Kodi (tests/kodi_stubs)
tools/                        build ZIP, generazione traduzioni e grafica
```

Tutta la logica è in moduli **senza dipendenze da Kodi**, quindi si sviluppa e si testa sul PC:

```bash
python3 -m pytest -q
```

## Personalizzare

- **Nome / id**: cambia `id` e `name` in `addon.xml` (e il nome della cartella, `ADDON_ID` in `tools/build_zip.py`, l'id in `resources/settings.xml`).
- **Testi**: modifica la tabella in `tools/gen_strings.py` e lancia `python3 tools/gen_strings.py`.
- **Grafica**: sostituisci `resources/media/icon.png` (512×512) e `fanart.jpg` (1920×1080), oppure modifica `tools/make_art.py`.
- **Nuove sorgenti**: aggiungi una classe accanto a `IptvOrg` in `catalog.py` che restituisca liste di `Channel`.
- **Debug**: abilita il log di debug in Kodi; i messaggi hanno il prefisso `[plugin.video.worldtv]`.

## Idee per i prossimi passi

- Guida TV (EPG) da XMLTV, con il programma in onda nella descrizione del canale
- Integrazione con **IPTV Simple Client** (export M3U + EPG per avere la TV nel menu "TV" di Kodi)
- Controllo automatico dei link non funzionanti
- Repository Kodi personale, per gli aggiornamenti automatici

## Nota legale

L'add-on elenca solo link pubblicati da terzi (iptv-org raccoglie stream liberamente accessibili). La disponibilità dipende dalle emittenti e alcuni canali possono essere visibili solo in certi Paesi. Usa playlist personali solo se hai il diritto di accedere a quei contenuti.

Licenza: MIT (vedi `plugin.video.worldtv/LICENSE`).
