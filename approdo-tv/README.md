# Approdo

Browser e downloader per Fire TV, pensato per il telecomando.

- Indirizzi e ricerca (DuckDuckGo, Google, Bing)
- Browser con puntatore virtuale, preferiti, cronologia, video a schermo intero
- Download con avanzamento e annullamento; installazione degli APK
- Solo API Android di base, nessuna libreria esterna. minSdk 22 (Fire OS 5)

Non funziona sui dispositivi con Vega OS, che non eseguono APK Android.

## Telecomando (nel browser)

| Tasto | Azione |
|---|---|
| Frecce | muovono il puntatore (in cima alla pagina, "su" va alla barra) |
| OK | clic |
| ◀◀ / ▶▶ | scorrono la pagina |
| ☰ | barra degli indirizzi |
| Indietro | pagina precedente, poi Home |

## Compilare

Servono JDK 17+, Gradle 8.9+ e l'SDK Android (platform 34).

    gradle assembleDebug     # app/build/outputs/apk/debug/app-debug.apk
    tests/run.sh             # prove di indirizzi e download, senza SDK

## Installare sulla Fire TV

1. Impostazioni › La mia Fire TV › Opzioni sviluppatore: attiva "Debug ADB"
   (se la voce manca: Informazioni, premi 7 volte sul nome del dispositivo).
2. Dal computer: `adb connect IP_DELLA_TV` e poi `adb install app-debug.apk`.
3. Per installare app da Approdo, autorizzalo in "Installa app sconosciute".

## Limiti della versione 1.0

- I download continuano solo finché il sistema tiene viva l'app.
- Una sola scheda del browser.
- Non sono supportati i link `blob:` e `data:`.
