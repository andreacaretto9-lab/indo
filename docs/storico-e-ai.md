# Lettura dello storico e messaggi personalizzati

## Il problema (primo giro del 9/12)

Il riassunto per Chiara e il messaggio usavano solo i **primi 300 caratteri** della Timeline e un template
fisso. Due esempi segnalati da Andrea:
- una socia compra **sempre pacchetti singoli** → andava proposto il carnet da 10;
- una socia ha detto che **compra solo se comprano anche le amiche** → andava chiesto cosa ha deciso il
  gruppo, ricordando che le lezioni serali come quella che ha fatto hanno 3-4 posti anche prenotando all'ultimo.

## Come funziona adesso

Per ogni task del giorno (solo quelle che superano cadenze e tetto) Boost apre la scheda e legge:

| Dato | Da dove | Cosa ne ricava (`src/boost/profilo.py`, regole senza AI) |
|---|---|---|
| Timeline completa (fino a 6.000 caratteri) | Info → Timeline | temi nei commenti: decide con amici/gruppo, partner, prezzo, orari, salute, vacanze |
| Pagamenti | Dati di pagamento | quante sessioni singole ha comprato, se ha mai preso un carnet; risparmio con il carnet da 10 calcolato dal listino in `config.yaml` (24 € → 20,50 € a lezione, 35 € ogni 10 lezioni) |
| Orari delle sessioni | Prenotazioni | fascia preferita (mattina, pausa pranzo, pomeriggio, sera) |
| Posti liberi | Prossime sessioni | posti liberi nella sua fascia; **solo se** `club.posti_per_lezione` è compilato, altrimenti non cita numeri |

Poi `src/boost/ai.py` passa a Claude: sezione, motivo del contatto, messaggio-base, segnali, fatti e
Timeline ripulita. Claude restituisce in JSON 3 righe di riassunto per Chiara, il messaggio e 0-2 etichette.
Regole nel prompt: usare solo i fatti forniti (niente prezzi o posti inventati), riprendere quello che la
persona ha detto, niente vendita se c'è un problema fisico o delicato, messaggio vuoto se un commento dice di
non contattare.

**Se Claude non risponde, rifiuta o restituisce qualcosa di non valido, si usa il template** con i segnali
aggiunti al riassunto: il giro del mattino non si ferma mai per l'AI.

Per provare su una persona reale senza salvare nulla:
```bash
python -m boost anteprima email@socia.it client
```
Stampa pagamenti e orari letti (utile anche per verificare i selettori), segnali, riassunto e messaggio.

## Privacy

A Claude vanno: nome di battesimo, segnali, fatti, Timeline. Prima dell'invio vengono tolti email, telefoni e
id profilo (`_pulisci_timeline`). Restano i contenuti dei commenti, che possono contenere dati personali.
Da verificare/decidere prima dell'uso: termini commerciali e DPA di Anthropic per l'API (conservazione dei
dati), aggiornamento dell'informativa privacy del club, eventuale scelta di escludere i commenti con temi
di salute.

## Costi (stima da verificare, non misurata)

Prezzi API in vigore secondo la documentazione Anthropic consultata il 9/12/2026 (per milione di token):

| Modello | Input | Output |
|---|---|---|
| Claude Opus 5.5 (impostato in `config.example.yaml`) | 4 $ | 20 $ |
| Claude Sonnet 5.5 | 2 $ | 10 $ |
| Claude Haiku 5.5 | 0,10 $ | 0,50 $ |

Ipotesi **non misurate**: circa 3.000 token in ingresso e 1.000 in uscita (ragionamento compreso, con
`effort: low`) per task; 30 task al giorno, 26 giorni al mese, più circa 10 chat valutate dall'agente
WhatsApp ogni sera.

| Modello | Per task | Al mese (stima) |
|---|---|---|
| Opus 5.5 | ~0,03 $ | ~25-30 $ |
| Sonnet 5.5 | ~0,016 $ | ~13-15 $ |
| Haiku 5.5 | ~0,001 $ | ~1 $ |

`solo_con_storico: true` evita le chiamate per le schede senza commenti né acquisti, quindi il costo reale
dovrebbe essere più basso. **Da fare**: misurare i token veri su una settimana (l'API li restituisce in
`usage`) e scegliere il modello confrontando la qualità dei messaggi su 10-20 casi reali con `anteprima`.
Il modello si cambia in `config.yaml` → `ai.modello`.

Chiave: `ANTHROPIC_API_KEY` sul PC del club (oppure `ant auth login`).
