# World TV — add-on Kodi per la TV di tutto il mondo

🇬🇧 [English version](README.md)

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

## Installazione (dal repository, con aggiornamenti automatici)

World TV ha un suo repository Kodi, ospitato in questo repository GitHub (cartella `repo/`): niente server.

1. In Kodi abilita **Impostazioni → Sistema → Add-on → Sorgenti sconosciute**.
2. Scarica **una volta sola** il repository:
   `https://raw.githubusercontent.com/Claudiocli/wpt/refs/heads/claude/kodi-world-tv-plugin-qbx91s/repo/repository.worldtv-1.0.1.zip`
   (su Fire TV con l'app *Downloader*) e installalo da **Add-on → Installa da file zip**.
3. **Add-on → Installa da repository → World TV Repository → Add-on video → World TV → Installa**.

Da qui in poi Kodi installa da solo le nuove versioni.

### Pubblicare un aggiornamento

1. Aumenta `version` in `plugin.video.worldtv/addon.xml` (es. 0.2.0 → 0.2.1) e aggiorna `<news>`.
2. `python3 tools/build_repo.py` (ricrea `repo/`; il test `tests/test_repo.py` ricorda di farlo).
3. Commit e push. Kodi controlla il repository all'avvio e periodicamente.

Il repository punta al branch `claude/kodi-world-tv-plugin-qbx91s`: se sposti il codice su un altro branch, cambia gli indirizzi in `repository.worldtv/addon.xml`, alza la sua versione e ricostruisci.

ZIP singolo, senza repository: `python3 tools/build_zip.py` crea `dist/plugin.video.worldtv-<versione>.zip`.

## Sezione TV di Kodi (canali + guida TV)

Kodi mostra nella sezione **TV** solo i canali di un "client PVR". World TV configura **automaticamente** **IPTV Simple Client**, l'add-on ufficiale di Kodi per la TV in diretta:

1. Apri **World TV → TV in diretta (sezione TV di Kodi)** (oppure *Impostazioni → TV in diretta → Configura automaticamente la sezione TV*).
2. Rispondi alle conferme. L'add-on:
   - crea `channels.m3u` e `guide.xml`;
   - installa IPTV Simple Client se manca;
   - propone di disattivare gli altri client PVR, così vedi solo i canali di World TV;
   - sostituisce la configurazione di IPTV Simple con una che legge i file di World TV (la vecchia viene salvata in `userdata/addon_data/pvr.iptvsimple.backup-<data>`) e lo riavvia.
3. Canali in **TV → Canali**, guida in **TV → Guida**.

Se vedi ancora canali vecchi: *Impostazioni → PVR e TV in diretta → Generale → Cancella dati* (Kodi non permette agli add-on di farlo).

Configurazione manuale, se serve: in **IPTV Simple Client → Configura** imposta *Generale*: Posizione = **Percorso locale**, playlist M3U = `special://profile/addon_data/plugin.video.worldtv/tv/channels.m3u`; *EPG*: Posizione = **Percorso locale**, XMLTV = `special://profile/addon_data/plugin.video.worldtv/tv/guide.xml`.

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
        ├── pvrsetup.py       configurazione automatica di IPTV Simple Client
        ├── service.py        servizio che aggiorna lista e guida in background
        └── plugin.py         router e interfaccia Kodi
tests/                        pytest + finti moduli Kodi (tests/kodi_stubs)
repository.worldtv/            add-on "repository" per Kodi
repo/                         repository Kodi pubblicato (generato da tools/build_repo.py)
tools/                        build ZIP/repository, traduzioni, grafica
```

Tutta la logica è in moduli **senza dipendenze da Kodi**, quindi si sviluppa e si testa sul PC:

```bash
python3 -m pytest -q
```

## Personalizzare

- **Nome / id**: cambia `id` e `name` in `addon.xml`, il nome della cartella, l'id in `resources/settings.xml` e in `RunPlugin(plugin://...)`, e `ADDONS` in `tools/build_repo.py`.
- **Testi**: modifica la tabella in `tools/gen_strings.py` e lancia `python3 tools/gen_strings.py`.
- **Grafica**: sostituisci `resources/media/icon.png` (512×512) e `fanart.jpg` (1920×1080), oppure modifica `tools/make_art.py`.
- **Nuove sorgenti**: aggiungi una classe accanto a `IptvOrg` in `catalog.py` che restituisca liste di `Channel`.
- **Debug**: abilita il log di debug in Kodi; i messaggi hanno il prefisso `[plugin.video.worldtv]`.

## Idee per i prossimi passi

- Guida TV generata da te con GitHub Actions (iptv-org/epg), per avere più canali con la guida
- Controllo automatico dei link non funzionanti
- GitHub Action che ricostruisce `repo/` automaticamente a ogni push

## Protezione e sicurezza

- **Canali a pagamento nascosti**: i canali con nomi di servizi a pagamento (Sky, DAZN, beIN, Canal+, HBO, Eurosport, ...) sono nascosti di default, anche nelle playlist personali e nella sezione TV: un link gratuito a questi canali è quasi sempre pirata. Eccezione: Sky TG24, gratuito in Italia. Elenco in `PAID_PATTERNS` (`resources/lib/catalog.py`).
- **Contenuti per adulti nascosti** di default.
- **Avviso di uso responsabile** da accettare al primo avvio.
- **Download protetti**: limiti di dimensione, protezione da "zip bomb" e da file XML con entità (attacchi che esauriscono la memoria).
- **Repository verificato**: Kodi controlla l'impronta SHA-256 di ogni ZIP prima di installarlo.

Le due opzioni di filtro si trovano in *Impostazioni → Generale → Protezione*.

## Nota legale

L'add-on elenca solo link pubblicati da terzi (iptv-org raccoglie stream liberamente accessibili). La disponibilità dipende dalle emittenti e alcuni canali possono essere visibili solo in certi Paesi. Usa playlist personali solo se hai il diritto di accedere a quei contenuti.

Licenza: **GPL-2.0-or-later**, la stessa di Kodi (vedi `LICENSE`). Il software è fornito senza alcuna garanzia.
