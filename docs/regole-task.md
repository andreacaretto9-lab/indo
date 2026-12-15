# Regole delle task

Decisioni prese da Andrea fino al 9/12/2026. Dove c'è scritto **aperto**, la decisione manca ancora.

## Calendario dei giri

| Giro | Quando | Cosa produce |
|---|---|---|
| morning | ogni giorno alle 07:00 (ora di Roma) | prove di domani, richiami in calendario, follow-up prove, web offer non prenotate, carrelli, pagamenti, inattivi 16-40 giorni |
| prove | consigliato anche alle 14:00 | aggiunge le prove di domani prenotate dopo le 7 (senza duplicare) |
| clients | ogni 3 giorni, insieme al morning | Client con 2 sessioni o meno |
| evening | ogni giorno alle 21:30 | aggiorna i percorsi, agente WhatsApp, sync su MyH4C |

Chi ricontattare e quando lo decidono i **percorsi**: vedi `docs/cadenze.md` (cadenze per stato, esiti, tetto giornaliero).

## Sezioni (in ordine di priorità)

### 1. Prove di domani (`prova`) — decisione di Andrea del 9/12
- Le prove si confermano **il giorno prima**. Chi prenota in giornata non riceve nessun messaggio.
- Fonte: `#/sessions`, lezioni di domani → partecipanti con sigla F (First Booking). Se nei giorni successivi
  Chiara non lavora (`club.giorni_senza_reception`), si preparano anche quelli (es. sabato: domenica e lunedì).
- Per ognuno aprire la scheda: telefono, data web offer, commenti precedenti (servono per personalizzare).
- Messaggio: benvenuto, orario, indirizzo (Via Triumplina 48, due parcheggi ampi), cosa portare (abbigliamento comodo, scarpe pulite, borraccia; guanti e fasciature inclusi nell'offerta), arrivare 10 minuti prima.

### Richiami in calendario (`richiamo`)
- Se Chiara fissa una data (campo "Richiamare il", pulsanti Domani/+2/+7, oppure scrivendo nel commento
  "la richiamo giovedì"), quel giorno la persona ricompare in questa sezione, con l'ultima nota.
- Il richiamo vince sulla cadenza e non slitta mai per il tetto giornaliero.

### 2. Follow-up prove (`followup`)
- 1° contatto: chi fa la prova **oggi** ("Manda entro 3 ore" dopo la lezione).
- Poi lista `deb_no` (debuttanti senza acquisto): cadenza +24h, +48h, +7gg, poi parcheggiato (`docs/cadenze.md`).
- La sequenza si ferma se la persona diventa C o M.
- Se in Timeline c'è un'offerta attiva (es. SECOND CHANCE) indicarne la scadenza nel tag.

### 3. Web offer non prenotate (`webofferta`)
- Fonte: lista `wo_no`. Cadenza: subito, +48h, +7gg, poi parcheggiato (prima era ogni mattina).
- Messaggio con 2 orari concreti della settimana con posti liberi (da `#/sessions`).

### 4. Client con 2 sessioni o meno (`client`) — ogni 3 giorni
- Fonte: Fitboxer → Filtra → Per tipo: Client. Per ogni Client: contatore `Sessioni N` nella scheda Prenotazioni.
- Task se `1 ≤ N ≤ 2`, oppure `N = 0` **e** ultimo allenamento negli ultimi 30 giorni.
- Escludere staff e account di prova (`config.yaml`).
- Il messaggio spinge verso l'**abbonamento** (diventare Member), non verso un nuovo pacchetto.
- Se la persona è anche nei carrelli abbandonati, una sola task che unisce le due cose.

### 5. Carrelli abbandonati (`carrello`)
- Fonte: Ordini → Carrello abbandonato, mese corrente (e mese precedente nei primi 7 giorni del mese).
- Escludere chi ha poi completato un acquisto.
- Priorità: ex iscritti che provano a rientrare, importi alti, debuttanti.

### 6. Pagamenti non andati a buon fine (`pagamento`)
- Fonte: Ordini → Pagamenti, stato `Non pagato`, mese corrente.
- **Aperto:** cosa fare se chi non ha pagato è anche inattivo da più di 40 giorni (2 casi il 9/12, con la regola dei 30). Regola inattivi direbbe "non toccare", ma c'è un pagamento in sospeso.

### 7. Inattivi 16-40 giorni (`inattivo`)
- Fonte: Engagement, ultima sessione tra 16 e 40 giorni fa (limite alzato da 30 a 40 da Andrea il 15/12).
- Escludere chi ha una prenotazione futura (pannello Fitboxer Detail: `Bookings > 0`). Chi ha una prenotazione **oggi** diventa una task "bentornato".
- Prima i soci da 1-3 mesi (rischio abbandono più alto).
- **Oltre 40 giorni: nessuna task.**

## Campi di una task

Vedi `sql/schema.sql`: oltre ai dati della persona, `contesto` (3 righe di riassunto), `msg`, `fonte_msg`
(`ai`/`template`), `tentativo`, `origine` (per i richiami), i campi di lavoro di Chiara (`fatto`, `esito`,
`commento`, `richiamo` con i loro orari) e quelli della sync (`sync`, `sync_errore`, `sync_n`).

Id della task: `AAAAMMGG-<sez>-<cognome>-<4 caratteri dall'email>` (stabile, così un secondo giro nello stesso
giorno aggiorna invece di duplicare, e due omonimi restano distinti). **Non sovrascrivere** mai i campi di
lavoro né il messaggio se la task esiste già.

## Sync serale dei commenti
- Per ogni task **lavorata** (Fatto, esito, commento o richiamo) e con `sync` vuoto. Ogni modifica dalla pagina
  azzera `sync`, così un cambiamento dopo la sync produce un commento "Aggiornamento".
- Titolo: `Boost · <nome sezione>`. Testo, per esempio: `WhatsApp inviato da Chiara il 09/12 alle 10:32.
  Messaggio: «…» Esito: Risposto. Note di Chiara: … Da ricontattare gio 17/12.` (`src/boost/sync.py`).
  **"Fatto" da solo basta** a scrivere che il messaggio WhatsApp è stato inviato.
- Verifica del toast e della Timeline; poi `sync = now`. In caso di errore `sync_errore` con il motivo.
- Poi i commenti dell'agente WhatsApp approvati (`docs/whatsapp.md`).
- Il giro del mattino dopo legge anche i commenti nuovi scritti direttamente in MyH4C, per tenere allineato il contesto.

## Resoconto
- Giornaliero a Chiara: task fatte e non fatte per sezione, commenti scritti.
- Settimanale ai soci (canale da decidere): fatte vs scadute, prove fatte e iscrizioni, inattivi contattati e rientrati.
