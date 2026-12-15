# Cadenze dei ricontatti (proposta del 9/12/2026, da rivedere con Andrea)

Obiettivo: ricontattare al momento giusto in base allo stato del cliente, poi **lasciarlo andare** quando
i tentativi non funzionano, così le task di un giorno restano gestibili.

## Le cadenze proposte

"+24h" = il giorno dopo il contatto precedente. I numeri sono in `config.yaml` → `regole.cadenze`
(`intervalli` = giorni di attesa tra un contatto e il successivo) e si cambiano senza toccare il codice.

| Stato / motivo | 1° contatto | 2° | 3° | 4° | Poi | Perché |
|---|---|---|---|---|---|---|
| **Debuttante** (prova fatta, non compra) | entro 3 ore dalla prova | +24h | +48h | +7gg dalla prova | parcheggiato | l'interesse è massimo subito dopo la prova e cala in fretta; il 4° contatto coincide con la scadenza tipica delle offerte post-prova |
| **Pagamento non riuscito** (member) | subito | +48h | +7gg | – | parcheggiato + da segnalare ad Andrea | sono soldi già dovuti: insistere un po' di più, ma non ogni giorno |
| **Carrello abbandonato** | +24h dall'abbandono | +48h | – | – | parcheggiato | se dopo due messaggi non conclude, non era il momento |
| **Client** con ≤ 2 sessioni | subito | +7gg | – | – | parcheggiato | è una proposta (abbonamento o carnet), non un'urgenza: si riprende alla lezione successiva |
| **Web offer** non prenotata | subito | +48h | +7gg | – | parcheggiato | prima ogni mattina finché non prenotava: troppe task e messaggi insistenti per una prova già pagata |
| **Inattivo** 16-40 giorni | a 16 giorni | +7gg (~23 gg) | – | – | parcheggiato | oltre 40 giorni non si contatta (decisione di Andrea, alzato da 30 il 15/12) |
| **Prova di domani** | il giorno prima | – | – | – | – | una conferma sola; chi prenota in giornata non riceve niente |

## Come l'esito cambia il percorso

| Esito scelto da Chiara | Effetto |
|---|---|
| Iscritto / sistemato | percorso **chiuso** (successo): nessuna altra task |
| Non interessato | percorso **chiuso**: nessuna altra task |
| Richiamare + data (o data scritta nel commento) | il richiamo **vince sulla cadenza**: la persona ricompare esattamente quel giorno, nella sezione "Richiami in calendario" |
| Richiamare senza data | richiamo tra `richiamo_default_giorni` (2) |
| Risposto / Non risponde / solo "Fatto" | si passa al contatto successivo della cadenza |
| Task non fatta | il percorso non avanza: domani la task ricompare con l'etichetta "In ritardo di N gg" |

Finiti i contatti, la persona è **parcheggiata**: non genera più task. Se dopo `nuovo_percorso_dopo_giorni`
(45) rientra in una lista (es. torna inattiva tra tre mesi) il percorso ricomincia da capo.

## Tetto giornaliero

`tetto_task_giorno` (30): oltre questo numero le task meno urgenti **slittano al giorno dopo** (non si
perdono: il loro percorso resta scaduto). Ordine di priorità:

1. prove di domani e richiami in calendario (non slittano mai, anche oltre il tetto);
2. pagamenti, follow-up prove, carrelli, client, web offer, inattivi (`priorita` in config);
3. dentro la stessa sezione: prima chi è in ritardo da più giorni, poi i primi contatti.

## Dove sta il codice

- `src/boost/cadenze.py`: tutta la logica (pura, testata in `tests/test_cadenze.py`)
- tabella `percorsi` su Supabase: un percorso per persona e motivo
- `python -m boost evening` aggiorna i percorsi con le task lavorate; `morning` li usa per decidere

## Punti aperti

- Debuttante: il 1° contatto "entro 3 ore" arriva in lista al mattino ("Manda entro 3 ore" dopo la lezione).
  Per le prove serali vuol dire scrivere a fine turno: va bene a Chiara?
- Pagamento non riuscito con inattivo > 40 giorni (2 casi il 9/12, con il vecchio limite di 30): oggi la task si crea.
- Il "segnala ad Andrea" dopo i 3 tentativi sui pagamenti per ora non manda nulla: serve decidere il canale.
