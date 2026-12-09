# Club Manager Boost

Strumento che ogni mattina dice alla club manager di Brooklyn Fitboxing Brescia chi contattare e con quale messaggio, leggendo i dati da MyH4C (che non ha API) con un browser automatizzato.

Per il contesto completo leggi prima `CLAUDE.md`.

## Cosa c'è nel progetto

| Percorso | Contenuto | Stato |
|---|---|---|
| `CLAUDE.md` | brief per Claude Code: obiettivo, regole non negoziabili, architettura | completo |
| `docs/myh4c-mappa.md` | come è fatto MyH4C: pagine, URL, selettori, stranezze | verificato a mano il 9/12 |
| `docs/regole-task.md` | quali task generare, quando, con quali dati | decisioni di Andrea, punti aperti segnati |
| `docs/cadenze.md` | quando ricontattare in base allo stato, quando lasciar andare, tetto giornaliero | **proposta da rivedere** |
| `docs/storico-e-ai.md` | lettura di commenti/acquisti/orari e messaggi personalizzati con Claude, costi | stime di costo da misurare |
| `docs/whatsapp.md` | agente serale che legge le chat e propone i commenti | manca la fonte dei messaggi (decisione) |
| `src/boost/` | codice Python + Playwright | logica testata (`tests/`); **scraping mai eseguito** contro MyH4C |
| `sql/schema.sql` | tabelle `tasks`, `percorsi`, `commenti_agente`, `wa_messaggi` con RLS e trigger sulle colonne | pronto, mai eseguito su Supabase |
| `web/index.html` | pagina di Chiara su Supabase (login con magic link, task, calendario richiami, proposte WhatsApp) | provata con dati finti |
| `supabase/functions/whatsapp-webhook` | riceve i messaggi dalla WhatsApp Cloud API | solo per l'opzione A di `docs/whatsapp.md` |
| `config.example.yaml` | impostazioni e regole | da copiare in `config.yaml` |

## Installazione sul PC del club

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt && pip install -e .
playwright install chromium
cp config.example.yaml config.yaml   # poi compilalo
export SUPABASE_SERVICE_KEY=...      # Windows: setx SUPABASE_SERVICE_KEY ...
export ANTHROPIC_API_KEY=...         # per la lettura dello storico con Claude (o `ant auth login`)
python -m boost login                # login manuale a MyH4C, una volta sola
```

## Pianificazione

macOS / Linux (`crontab -e`), PC impostato su ora italiana:
```
0 7 * * *   cd /percorso/club-manager-boost && .venv/bin/python -m boost morning  >> logs/morning.log 2>&1
0 14 * * *  cd /percorso/club-manager-boost && .venv/bin/python -m boost prove    >> logs/prove.log 2>&1
30 21 * * * cd /percorso/club-manager-boost && .venv/bin/python -m boost evening  >> logs/evening.log 2>&1
```
Windows: Utilità di pianificazione → tre attività giornaliere che eseguono `.venv\Scripts\python.exe -m boost morning` (07:00), `... prove` (14:00) e `... evening` (21:30), cartella di avvio = cartella del progetto, "esegui anche se l'utente non è connesso" disattivato (il browser ha bisogno della sessione utente).

Il giro dei Client parte da solo dentro `morning` ogni 3 giorni.

## Test

```bash
pip install pytest && python -m pytest tests      # logica pura: cadenze, richiami, profilo, sync, AI
node tests/test_richiami_js.mjs                   # riconoscimento date nella pagina (stessi casi)
```

## Ordine di lavoro consigliato con Claude Code

1. `boost login`, poi far girare `scrape.engagement` con il browser visibile e confrontare il numero di soci con MyH4C.
2. Verificare uno per uno: `sessioni_giorno` (oggi e domani), `sessioni_settimana`, `lista_summary`, `ordini`, `elenco_client` + `sessioni_residue`, `pagamenti_persona`, `orari_persona`.
3. `python -m boost anteprima <email> client` su 10-20 persone note (ad esempio i due casi citati in `docs/storico-e-ai.md`) per giudicare riassunti e messaggi e scegliere il modello.
4. Creare il progetto Supabase (regione UE), eseguire `sql/schema.sql`, inserire l'email di Chiara in `staff`.
5. Compilare `SUPABASE_URL` e `SUPABASE_ANON_KEY` in `web/index.html` e pubblicare la cartella `web/` su hosting statico gratuito; in Supabase → Authentication → URL configuration aggiungere l'indirizzo della pagina.
6. Provare `evening` su 1-2 commenti con Andrea presente, poi attivare la pianificazione.
7. Decidere la fonte dei messaggi WhatsApp (`docs/whatsapp.md`).

## Costi stimati (da verificare)

Supabase piano gratuito, hosting statico gratuito, Playwright gratuito. Claude per lo storico e l'agente WhatsApp: da circa 1 $ a circa 30 $ al mese a seconda del modello (stima non misurata, dettagli in `docs/storico-e-ai.md`); con `ai.attivo: false` si torna ai soli template, a costo zero. WhatsApp Cloud API: da verificare (`docs/whatsapp.md`). Poi c'è il PC del club, che deve restare acceso.
