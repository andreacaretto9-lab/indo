# Club Manager Boost — istruzioni per Claude Code

Leggi questo file per intero prima di toccare il codice. Poi leggi `docs/myh4c-mappa.md` (come è fatto il gestionale), `docs/regole-task.md` (cosa deve produrre Boost), `docs/cadenze.md` (quando ricontattare), `docs/storico-e-ai.md` (lettura dello storico con Claude) e `docs/whatsapp.md` (agente serale).

## Cos'è

Boost affianca **MyH4C** (https://myh4c.brooklynfitzone.com), il gestionale del franchising Brooklyn Fitboxing, per il club di **Brescia** (Via Triumplina 48). Ogni mattina prepara alla club manager (Chiara) la lista delle persone da contattare, ognuna con contesto e messaggio WhatsApp già scritto. La sera riporta su MyH4C i commenti che Chiara ha scritto in Boost.

- MyH4C **non ha API**. Si legge e si scrive solo dall'interfaccia web, con un browser automatizzato (Playwright).
- Il contratto di franchising permette di copiare i dati fuori da MyH4C e di usare automazioni (confermato da Andrea, socio).
- MyH4C resta il **registro ufficiale**. Boost è uno strumento di lavoro.
- Chiara non è tecnica: deve ricevere un lavoro finito (una pagina con le task), mai un file da interpretare.
- Budget mensile: il più basso possibile. Preferire piani gratuiti (Supabase free, hosting statico gratuito) e niente LLM dove bastano regole e template.

## Stato attuale (9 dicembre 2026)

- È stato fatto un primo giro **a mano**, guidato da Claude in Chrome: dati letti da MyH4C, 38 task del giorno salvate in una pagina Claude (artifact con database). La pagina di riferimento è in `web/index.html`.
- La **scrittura dei commenti** su MyH4C è stata provata con successo su una scheda di test (commento salvato, verificato e poi cancellato).
- Il codice in `src/` è uno **scheletro di partenza scritto senza poterlo eseguire** contro MyH4C. I selettori vengono da sessioni reali, ma vanno verificati uno per uno con il browser aperto (`headless=False`) prima di fidarsi. I nuovi scraper (`sessioni_giorno`, `sessioni_settimana`, `pagamenti_persona`, `orari_persona`) sono scritti **senza aver visto** quelle pagine: segnati con TODO.
- La logica pura (cadenze, richiami, profilo, testi della sync, ripiego AI) è testata in `tests/`. La pagina web è stata provata solo con un finto Supabase.

## Architettura obiettivo

```
PC del club (Windows o Mac, sempre acceso, fuso Europe/Rome)
 └─ Playwright con profilo Chrome persistente (login MyH4C fatto una volta a mano)
     ├─ 07:00  boost morning   → legge MyH4C → percorsi/cadenze → tetto → storico + Claude → task → Supabase
     ├─ 14:00  boost prove     → aggiunge le prove di domani prenotate dopo le 7
     ├─ ogni 3 giorni (dentro morning) → lezioni residue dei Client → task "client"
     └─ 21:30  boost evening   → aggiorna percorsi → agente WhatsApp → task lavorate e commenti approvati → MyH4C
Supabase (tasks, percorsi, commenti_agente, wa_messaggi; RLS) ←→ pagina web Boost (statica, magic link)
WhatsApp Cloud API (opzionale) → Edge Function whatsapp-webhook → wa_messaggi
```

## Regole non negoziabili

1. **Mai cliccare** in MyH4C: la "X" accanto ai partecipanti di una lezione (cancella la prenotazione), "Regala" e "Rimuovi" nella finestra Sessioni, "Rimuovi" sui commenti, "Crea" negli ordini, e qualsiasi pulsante di pagamento. L'automazione legge; scrive **solo** commenti.
2. Ogni commento si scrive sulla scheda identificata da **id profilo** (`#/fitboxers/<id>`) o, se manca, da **email** (unica). Mai solo per nome: esistono omonimi.
3. Dopo ogni commento, verificare il toast di conferma e che il commento compaia in Timeline. Se non c'è, segnare la task come fallita, non riprovare all'infinito.
4. Inattivi da più di 40 giorni: **non si contattano** (decisione di Andrea; era 30, alzato a 40 il 15/12).
5. I dati personali (telefoni, email, commenti) restano in Supabase con RLS, server UE. Niente log in chiaro su servizi esterni. A Claude (API) va solo il nome di battesimo e la Timeline ripulita da email, telefoni e id (`ai._pulisci_timeline`).
6. Il browser va lanciato con `timezone_id="Europe/Rome"`: MyH4C mostra le date nel fuso del browser.
7. Il repository GitHub è **pubblico**: niente dati reali di soci o staff nel codice, nei test o nei documenti (email reali solo in `config.yaml`, che non va in git).

## Comandi previsti

```
python -m boost morning     # task del giorno
python -m boost prove       # solo prove di domani (da rilanciare nel pomeriggio)
python -m boost clients     # Client con 2 sessioni o meno (ogni 3 giorni)
python -m boost evening     # percorsi + agente WhatsApp + sync su MyH4C
python -m boost anteprima <email> [sez]   # storico + messaggio di una persona, senza salvare
python -m boost login       # apre il browser per il primo login manuale
```

## Come lavorare

- Parti da `boost login`, poi verifica ogni scraper da solo (`python -m boost.scrape.engagement` ecc.) con il browser visibile.
- Se un selettore non funziona, guarda `docs/myh4c-mappa.md` sezione "Stranezze": quasi tutti i problemi del primo giro sono lì.
- Prima di attivare `evening` in automatico, fai girare la sync su 1-2 commenti di prova con Andrea presente.
- Scrivi i testi rivolti a Chiara e ai soci in italiano.
