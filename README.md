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
| **TV in diretta** | prepara lista canali e guida TV per la sezione **TV** di Kodi (vedi sotto) |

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

## Sezione TV di Kodi (canali + guida TV)

Kodi mostra nella sezione **TV** solo i canali di un "client PVR". World TV prepara i file per **IPTV Simple Client**, l'add-on ufficiale di Kodi:

1. Apri **World TV → TV in diretta**: l'add-on crea `channels.m3u` e `guide.xml`, propone di installare IPTV Simple Client e mostra le istruzioni.
2. In **IPTV Simple Client → Configura**:
   - *Generale*: Posizione = **Percorso locale**, playlist M3U = `special://profile/addon_data/plugin.video.worldtv/tv/channels.m3u`
   - *EPG*: Posizione = **Percorso locale**, XMLTV = `special://profile/addon_data/plugin.video.worldtv/tv/guide.xml`
3. Riavvia Kodi: canali in **TV → Canali**, guida in **TV → Guida**.

Un servizio in background rigenera i file ogni 12 ore (configurabile). Nelle impostazioni (**TV in diretta**) scegli:
- **Paesi**: codici separati da spazi, es. `IT SM VA CH`; i preferiti vengono aggiunti in cima.
- **Indirizzi guida TV**: uno o più file XMLTV (anche `.gz`). Predefinito: guida Italia di epgshare01. I canali vengono abbinati alla guida per id o per nome ("Rai 1 HD (1080p)" → "rai1"); la guida viene ridotta ai soli canali in lista, per restare leggera.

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
        ├── livetv.py         export M3U + guida XMLTV per la sezione TV (Python puro)
        ├── service.py        servizio che aggiorna lista e guida in background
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

- Guida TV generata da te con GitHub Actions (iptv-org/epg), per avere più canali con la guida
- Controllo automatico dei link non funzionanti
- Repository Kodi personale, per gli aggiornamenti automatici

## Nota legale

L'add-on elenca solo link pubblicati da terzi (iptv-org raccoglie stream liberamente accessibili). La disponibilità dipende dalle emittenti e alcuni canali possono essere visibili solo in certi Paesi. Usa playlist personali solo se hai il diritto di accedere a quei contenuti.

Licenza: MIT (vedi `plugin.video.worldtv/LICENSE`).
