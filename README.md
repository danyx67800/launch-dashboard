# Launch Dashboard

App per [umbrelOS](https://umbrel.com) per guardare i lanci SpaceX (Starship, Falcon 9, Falcon Heavy) con la telemetria in tempo reale, su uno o più schermi sincronizzati.

**Progetto non ufficiale per uso personale, senza alcun legame con SpaceX.**

![Attesa del prossimo lancio](lanci-dashboard/galleria/1.jpg)

## Installazione su umbrelOS

1. Apri l'**App Store** di umbrelOS, poi il menu `⋯` in alto a destra e **Community App Stores**.
2. Incolla `https://github.com/danyx67800/launch-dashboard` e premi **Add**.
3. Apri lo store **Lanci**, scegli **Launch Dashboard** e installala.

L'app risponde su `http://umbrel.local:8138`. Funziona su processori amd64 e arm64.

## Uso

1. Apri l'app: arrivi ai comandi. Scegli un lancio o incolla l'indirizzo di un broadcast di X.
2. Su ogni dispositivo apri l'indirizzo dello schermo che vuoi, oppure cambia il ruolo dai comandi.

| Indirizzo | Che cosa mostra |
|---|---|
| `/control` | comandi: lancio, schermi, disposizione, barra del tempo |
| `/live` | video a tutto schermo con la grafica, e l'audio |
| `/booster`, `/ship` | primo e secondo stadio |
| `/telemetria` | i due stadi insieme |
| `/mission` | conto, timeline, grafici, mappa nominale |
| `/all` | tutto in uno |
| `/riepilogo` | lanci registrati, con CSV e JSON |

- **Accesso.** Ogni dispositivo deve aver fatto l'accesso a Umbrel. Per un televisore scomodo da usare puoi togliere la richiesta dalle impostazioni dell'app in umbrelOS ("Require Umbrel login"): da quel momento chiunque sia nella tua rete può aprirla e comandarla.
- **HTTPS.** Con umbrelOS 2 l'app risponde anche su `https://umbrel.local:8138`. Serve per tenere acceso lo schermo e per aprire le finestre sui monitor: con `http://` i browser non lo permettono. Il browser avvisa che il certificato non è riconosciuto.

## Da dove vengono i dati

Ogni valore mostra la sua origine:

- `WEBCAST`: letto dalla grafica impressa nel video. SpaceX non offre una telemetria pubblica.
- `SIMULATA`: profilo tipico del volo, quando il webcast non si legge. È attenuato e sempre segnalato.
- `--`: nessun dato.

Il calendario viene da [Launch Library 2](https://thespacedevs.com/llapi), solo lanci SpaceX. Il video arriva da X e **non viene salvato**; la telemetria letta sì, in file JSON.

## Limiti

- Di Falcon Heavy si legge solo l'orologio: su `/live` e `/all` resta in vista la grafica originale, sugli altri schermi i valori sono SIMULATA.
- La mappa e gli orari degli eventi sono nominali.
- Se X cambia il modo di distribuire il video serve una versione nuova dell'app. Nel frattempo si può incollare a mano l'indirizzo `.m3u8` del flusso.
- Se cambia la grafica del webcast si può ricalibrare la lettura da `/calibra.html`.

## Consumi

Misurati con `strumenti/carico.py` su un Mac con processore Apple, webcast a 720p.

| CPU a disposizione | Letture al secondo | Usa | Memoria | Tiene il passo |
|---|---|---|---|---|
| 4 core | 10 | 14–20% di un core | 165–205 MB | sì |
| 25% di un core | 5, ridotte da sole | 25% di un core | 225–235 MB | sì, dopo qualche secondo di ritardo all'inizio |
| 15% di un core | | 15% di un core | 270 MB | no |

Se il computer non sta al passo, l'app dimezza da sola le letture. Su Raspberry Pi non è stato misurato.

## Sviluppo

Serve Python 3.12.

```bash
python3.12 -m venv .venv && .venv/bin/pip install --require-hashes -r requirements.txt
```

```bash
.venv/bin/python -m uvicorn app.server:app --port 8138
```

Prove senza rete:

```bash
.venv/bin/python test/server.py && .venv/bin/python test/pacchetto.py && node --test test/*.test.mjs
```

### Pubblicare una versione

1. Cambia `version` in `lanci-dashboard/umbrel-app.yml` e scrivi le novità in `releaseNotes`.
2. Porta la modifica su `main` e crea il tag corrispondente, per esempio `v1.0.1`.

GitHub Actions prova il codice, costruisce l'immagine per amd64 e arm64, la pubblica su GHCR e scrive nello store la versione con il suo digest. La prima volta il pacchetto su GHCR va reso pubblico a mano: pagina del pacchetto, **Package settings**, **Change visibility**.

Aggiorna `yt-dlp` in `requirements.in` se i broadcast di X smettono di aprirsi, poi rigenera `requirements.txt` con `pip-compile --generate-hashes --strip-extras requirements.in`.

## Componenti di altri

hls.js (Apache 2.0), carattere D-DIN Expanded di Datto (SIL OFL 1.1, testo in `app/web/font`), FFmpeg (GPL, eseguito come programma separato), yt-dlp (Unlicense), OpenCV (Apache 2.0). Marchi e immagini del webcast appartengono ai rispettivi proprietari e non sono inclusi.
