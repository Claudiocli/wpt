#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 claudiocli
"""Generate the Kodi strings.po files from a single table.

Edit STRINGS below, then run:  python3 tools/gen_strings.py
"""

import io
import os

# id: (English, Italian)
STRINGS = {
    30000: ("Countries", "Paesi"),
    30001: ("Categories", "Categorie"),
    30002: ("Languages", "Lingue"),
    30003: ("Favourites", "Preferiti"),
    30004: ("Search", "Cerca"),
    30005: ("My playlists", "Le mie playlist"),
    30006: ("Recently watched", "Visti di recente"),
    30007: ("Settings", "Impostazioni"),
    30008: ("All channels", "Tutti i canali"),
    30009: ("Other", "Altro"),
    30010: ("Add to favourites", "Aggiungi ai preferiti"),
    30011: ("Remove from favourites", "Rimuovi dai preferiti"),
    30012: ("Added to favourites", "Aggiunto ai preferiti"),
    30013: ("Removed from favourites", "Rimosso dai preferiti"),
    30014: ("No channels found", "Nessun canale trovato"),
    30015: ("Unable to load the list. Check your connection.",
            "Impossibile caricare la lista. Controlla la connessione."),
    30016: ("Search channels", "Cerca canali"),
    30017: ("Cache cleared", "Cache svuotata"),
    30019: ("Clear history", "Cancella cronologia"),
    30020: ("Move up", "Sposta in alto"),
    30021: ("Move down", "Sposta in basso"),
    30022: ("No playlist configured. Add one in the settings.",
            "Nessuna playlist configurata. Aggiungine una nelle impostazioni."),
    30024: ("New search", "Nuova ricerca"),
    30027: ("Loading the full channel list...", "Caricamento della lista completa dei canali..."),
    30028: ("Live TV (Kodi TV section)", "TV in diretta (sezione TV di Kodi)"),
    30029: ("Updating channel list and TV guide...", "Aggiornamento lista canali e guida TV..."),
    30030: ("%d channels, %d with TV guide", "%d canali, %d con guida TV"),
    30031: ("IPTV Simple Client is needed to show the channels in the TV section. Install it now?",
            "Per vedere i canali nella sezione TV serve IPTV Simple Client. Installarlo ora?"),
    30032: ("Open the IPTV Simple Client settings now?", "Aprire ora le impostazioni di IPTV Simple Client?"),
    30033: ("How to set up the TV section", "Come configurare la sezione TV"),
    30034: ("The channel list and the TV guide are ready.[CR][CR]"
            "[B]Set up IPTV Simple Client once:[/B][CR]"
            "1. Add-ons > My add-ons > PVR clients > IPTV Simple Client > Configure "
            "(on Kodi 21: add or edit a configuration).[CR]"
            "2. General: Location = Local path, M3U playlist path =[CR]   [B]{m3u}[/B][CR]"
            "3. EPG: Location = Local path, XMLTV path =[CR]   [B]{epg}[/B][CR]"
            "   (you can type the path or browse to it)[CR]"
            "4. Press OK and restart Kodi.[CR][CR]"
            "Channels: TV > Channels. Guide: TV > Guide.[CR]"
            "World TV updates both files by itself every {hours} hours. "
            "Countries and guide sources can be changed in the add-on settings (Live TV).",
            "La lista canali e la guida TV sono pronte.[CR][CR]"
            "[B]Configura IPTV Simple Client una volta sola:[/B][CR]"
            "1. Add-on > I miei add-on > Client PVR > IPTV Simple Client > Configura "
            "(su Kodi 21: aggiungi o modifica una configurazione).[CR]"
            "2. Generale: Posizione = Percorso locale, Percorso playlist M3U =[CR]   [B]{m3u}[/B][CR]"
            "3. EPG: Posizione = Percorso locale, Percorso XMLTV =[CR]   [B]{epg}[/B][CR]"
            "   (puoi scrivere il percorso o cercarlo con Sfoglia)[CR]"
            "4. Premi OK e riavvia Kodi.[CR][CR]"
            "Canali: TV > Canali. Guida: TV > Guida.[CR]"
            "World TV aggiorna da solo i due file ogni {hours} ore. "
            "Paesi e fonti della guida si cambiano nelle impostazioni dell'add-on (TV in diretta)."),
    30035: ("Some sources could not be downloaded (see the Kodi log)",
            "Alcune fonti non sono state scaricate (vedi il log di Kodi)"),
    30036: ("Responsible use", "Uso responsabile"),
    30037: ("World TV does not host any stream: it only shows links to channels that broadcasters "
            "make freely available on the Internet.[CR][CR]"
            "Watch only content you have the right to watch. Using playlists with pay channels "
            "without a subscription (piracy) is illegal and can lead to fines for viewers too.[CR][CR]"
            "Channels that look like pay TV or adult content are hidden by default (Settings > General).",
            "World TV non ospita alcuno stream: mostra solo link a canali che le emittenti rendono "
            "liberamente disponibili su Internet.[CR][CR]"
            "Guarda solo contenuti che hai il diritto di vedere. Usare playlist con canali a pagamento "
            "senza abbonamento (pirateria) è illegale e può comportare multe anche per chi guarda.[CR][CR]"
            "I canali che sembrano a pagamento o per adulti sono nascosti di default (Impostazioni > Generale)."),
    30038: ("I agree", "Accetto"),
    30039: ("Exit", "Esci"),
    30040: ("Set up the TV section automatically", "Configura automaticamente la sezione TV"),
    30041: ("These PVR clients are active and add other channels to the TV section:[CR]{names}[CR][CR]"
            "Disable them, so that only World TV channels are shown?",
            "Questi client PVR sono attivi e aggiungono altri canali alla sezione TV:[CR]{names}[CR][CR]"
            "Disattivarli, per vedere solo i canali di World TV?"),
    30042: ("IPTV Simple Client will now be set up to show the World TV channels and guide. "
            "Its current configuration will be replaced (a backup copy is kept). Continue?",
            "Ora IPTV Simple Client verrà configurato per mostrare i canali e la guida di World TV. "
            "La configurazione attuale verrà sostituita (ne viene salvata una copia). Continuare?"),
    30043: ("Done! Channels are in TV > Channels and the guide in TV > Guide (the guide may take a minute)."
            "[CR][CR]Still seeing old channels? Settings > PVR & Live TV > General > Clear data.",
            "Fatto! I canali sono in TV > Canali e la guida in TV > Guida (la guida può richiedere un minuto)."
            "[CR][CR]Vedi ancora canali vecchi? Impostazioni > PVR e TV in diretta > Generale > Cancella dati."),
    30044: ("Automatic setup not completed: follow the manual steps.",
            "Configurazione automatica non completata: segui i passaggi manuali."),
    30045: ("Choose your region (local channels)", "Scegli la tua regione (canali locali)"),
    30046: ("None", "Nessuna"),
    30047: ("Regions", "Regioni"),
    30048: ("Choose countries", "Scegli i Paesi"),
    30049: ("Choose genre lists", "Scegli le liste per genere"),
    30051: ("TV section updated", "Sezione TV aggiornata"),
    30052: ("Diagnostics", "Diagnostica"),
    # settings
    30100: ("General", "Generale"),
    30101: ("Playback", "Riproduzione"),
    30102: ("Use InputStream Adaptive for HLS/DASH streams",
            "Usa InputStream Adaptive per gli stream HLS/DASH"),
    30103: ("Hide channels not available 24/7", "Nascondi i canali non disponibili 24/7"),
    30104: ("Hide geo-blocked channels", "Nascondi i canali geo-bloccati"),
    30105: ("Cache duration (hours)", "Durata cache (ore)"),
    30106: ("Clear cache", "Svuota cache"),
    30107: ("Sources", "Sorgenti"),
    30108: ("iptv-org address", "Indirizzo iptv-org"),
    30109: ("Custom User-Agent (optional)", "User-Agent personalizzato (facoltativo)"),
    30110: ("Group channels by category", "Raggruppa i canali per categoria"),
    30111: ("Lists", "Liste"),
    30112: ("My playlists (M3U)", "Le mie playlist (M3U)"),
    30113: ("Playlist 1 - name", "Playlist 1 - nome"),
    30114: ("Playlist 1 - URL or file", "Playlist 1 - URL o file"),
    30115: ("Playlist 2 - name", "Playlist 2 - nome"),
    30116: ("Playlist 2 - URL or file", "Playlist 2 - URL o file"),
    30117: ("Playlist 3 - name", "Playlist 3 - nome"),
    30118: ("Playlist 3 - URL or file", "Playlist 3 - URL o file"),
    30120: ("Live TV", "TV in diretta"),
    30121: ("Update channel list and guide automatically", "Aggiorna automaticamente lista canali e guida"),
    30122: ("Countries (codes, e.g. IT FR DE)", "Paesi (codici, es. IT FR DE)"),
    30123: ("Include favourites", "Includi i preferiti"),
    30124: ("TV guide (XMLTV) addresses, separated by spaces", "Indirizzi guida TV (XMLTV), separati da spazi"),
    30125: ("Update every (hours)", "Aggiorna ogni (ore)"),
    30126: ("Update now", "Aggiorna ora"),
    30127: ("Open IPTV Simple Client settings", "Apri impostazioni di IPTV Simple Client"),
    30128: ("Hide channels that look like pay TV (recommended)",
            "Nascondi i canali che sembrano a pagamento (consigliato)"),
    30129: ("Hide adult content (recommended)", "Nascondi i contenuti per adulti (consigliato)"),
    30130: ("Protection", "Protezione"),
    30131: ("Region code (e.g. IT-78)", "Codice regione (es. IT-78)"),
    30132: ("Show local channels of other regions", "Mostra i canali locali delle altre regioni"),
    30133: ("Genre lists (category codes)", "Liste per genere (codici categoria)"),
    30134: ("Languages of the genre lists (codes, e.g. ita eng)",
            "Lingue delle liste per genere (codici, es. ita eng)"),
    30135: ("Italian channel numbering (1 Rai 1, 5 Canale 5...)",
            "Numerazione italiana dei canali (1 Rai 1, 5 Canale 5...)"),
    30136: ("Use InputStream Adaptive in the TV section (try it if channels stall)",
            "Usa InputStream Adaptive nella sezione TV (provalo se i canali si bloccano)"),
    30137: ("No channels could be downloaded, so the previous list was kept.[CR][CR]"
            "Kodi cannot reach the sources (iptv-org, on GitHub). Check the internet connection. "
            "If other apps work, try another DNS (for example 1.1.1.1) on the router or a VPN, then try again.",
            "Non è stato possibile scaricare nessun canale, quindi è stata tenuta la lista precedente.[CR][CR]"
            "Kodi non raggiunge le fonti (iptv-org, su GitHub). Controlla la connessione a internet. "
            "Se le altre app funzionano, prova un altro DNS (per esempio 1.1.1.1) sul router oppure una VPN, poi riprova."),
    30138: ("On air now", "Ora in onda"),
    30139: ("No programme data yet.[CR][CR]Open Live TV (Kodi TV section) and set it up, "
            "then try again.",
            "Nessun dato sui programmi.[CR][CR]Apri Live TV (sezione TV di Kodi), configurala "
            "e riprova."),
    30140: ("Now", "Adesso"),
    30141: ("Next", "Dopo"),
    30142: ("Guide not available", "Guida non disponibile"),
    30143: ("On air - teletext style", "Ora in onda - stile Televideo"),
    30144: ("< PAGE", "< PAGINA"),
    30145: ("PAGE >", "PAGINA >"),
    30146: ("UP/DOWN: CHOOSE", "SU/GIU: SCEGLI"),
    30147: ("OK: WATCH", "OK: GUARDA"),
    30148: ("Full debug log (to find problems; turn off when done)", "Log di debug completo (per trovare problemi; spegni dopo l'uso)"),
    30149: ("Show the debug log", "Mostra il log di debug"),
    30150: ("Clear the debug log", "Cancella il log di debug"),
    30151: ("Debug log cleared", "Log di debug cancellato"),
    30152: ("The debug log is empty.[CR][CR]Turn on \"Full debug log\" in the settings, repeat what "
            "did not work, then open the log again.",
            "Il log di debug è vuoto.[CR][CR]Attiva \"Log di debug completo\" nelle impostazioni, "
            "ripeti ciò che non funzionava e riapri il log."),
    30153: ("More details are in the debug log (turn it on in the settings).",
            "Altri dettagli sono nel log di debug (attivalo nelle impostazioni)."),
}

HEADER = '''# Kodi Media Center language file
# Addon Name: World TV
# Addon id: plugin.video.worldtv
msgid ""
msgstr ""
"Project-Id-Version: plugin.video.worldtv\\n"
"MIME-Version: 1.0\\n"
"Content-Type: text/plain; charset=UTF-8\\n"
"Content-Transfer-Encoding: 8bit\\n"
"Language: {lang}\\n"
"Plural-Forms: nplurals=2; plural=(n != 1);\\n"

'''


def esc(text):
    return text.replace("\\", "\\\\").replace('"', '\\"')


def write(lang_dir, lang, translate):
    root = os.path.join(os.path.dirname(__file__), "..", "plugin.video.worldtv",
                        "resources", "language", lang_dir)
    os.makedirs(root, exist_ok=True)
    with io.open(os.path.join(root, "strings.po"), "w", encoding="utf-8", newline="\n") as out:
        out.write(HEADER.format(lang=lang))
        for sid in sorted(STRINGS):
            en, it = STRINGS[sid]
            out.write('msgctxt "#%d"\nmsgid "%s"\nmsgstr "%s"\n\n'
                      % (sid, esc(en), esc(it) if translate else ""))


if __name__ == "__main__":
    write("resource.language.en_gb", "en_GB", False)
    write("resource.language.it_it", "it_IT", True)
    print("strings.po written (%d strings)" % len(STRINGS))
