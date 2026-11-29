#!/usr/bin/env python3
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
