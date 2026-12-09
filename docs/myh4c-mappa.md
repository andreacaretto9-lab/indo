# Mappa di MyH4C (club Brescia)

Quello che è stato osservato il 9 dicembre 2026 usando l'account franchisee. Ogni voce dice se è **verificato** (visto funzionare) o **da verificare**.

App: single page application Quasar/Vue, routing con hash. Base: `https://myh4c.brooklynfitzone.com/#/`

## Percorso del cliente (sigle)

| Sigla | Stato | Nota |
|---|---|---|
| L | Lead | contatto senza acquisto (visto nei carrelli) |
| W (Andrea la chiama V) | Web Offer | ha comprato la prova online, non prenotata |
| F | First Booking / First Trial | ha prenotato la prova. Nell'elenco partecipanti il badge appare giallo con "1" (da verificare se è sempre così) |
| D | Debutant | ha fatto la prova, non ha ancora comprato |
| C | Client | compra pacchetti di sessioni. Con stellina = "Offerta web speciale" |
| M | Member | abbonamento |
| X (rossa su nero) | Ex / abbandonato | |

## Pagine utili

### Engagement — `#/dashboard/engagement` (verificato)
- Tabella "Fitboxers List" con tutti i soci (153 il 9/12). **Virtual scroll**: il contenitore è `.q-table__middle.q-virtual-scroll`; bisogna scorrere per far apparire tutte le righe.
- Colonne (`tbody tr td`): [0] checkbox, [1] nome + email, [2] telefono, [3] mesi da iscritto (Maturity), [4] ultima sessione tipo `Mar 8 Dic, 17:30` (**senza anno**: se la data risulta futura è dell'anno prima), [5] engage (pallini), [6] stato `Regular` / `At Risk` / `Rookie` / vuoto.
- Filtro in alto a destra: All / At Risk / …
- Cliccando la cella [1] di una riga si apre il pannello "Fitboxer Detail" a destra con: `Subscription <piano>`, `Next Booking <data>` (solo se esiste), `Bookings <N>`. È il modo più veloce per sapere se un inattivo ha già una prenotazione.
- "At Risk" non dipende solo dai giorni di assenza: c'è gente At Risk che si è allenata ieri (calo di frequenza).

### Prossime sessioni — `#/sessions` (verificato)
- Card per ogni lezione della settimana, raggruppate per giorno. Badge colorati con i conteggi (legenda in alto: grigio, giallo, nero, viola; viola = aggregatori).
- Il click programmatico sulla card **non** apre la lezione; un click vero del mouse sull'orario sì (`page.get_by_text("07:00").click()` dentro la sezione del giorno).
- Dettaglio `#/sessions/<id>`: intestazione con `Prenotazioni N`, `prove N`, `Allenatore` (spesso vuoto), elenco partecipanti (card con nome, sigla, email). **Accanto a ogni nome c'è una "X" che cancella la prenotazione: mai cliccarla.**
- Cliccando il nome si apre la scheda del fitboxer.

### Liste "secondo tentativo" della Summary (verificato)
- Web offer non prenotate: `#/dashboard/fitboxers/wo_no?from=AAAA-MM-GG&to=AAAA-MM-GG`
- Debuttanti senza acquisto dopo 24h: `#/dashboard/fitboxers/deb_no?from=AAAA-MM-GG&to=AAAA-MM-GG`
- Ogni voce: data evento, nome (cliccabile → scheda), sigla+email, per i debuttanti `data prova: trainer`. Gli orari sono nel fuso del browser.
- Da verificare: se allargando `from` al mese prima escono anche i casi di fine mese.

### Fitboxer — `#/fitboxers` (verificato)
- Ricerca: input con `aria-label="Cerca..."`, poi pulsante con testo `search CERCA`. Funziona per email (risultato unico).
- `Filtra` → `Per tipo`: Web Offer, First Booking, Debutant, Client, Member, Ex-Member. Con Client compare il sotto-filtro "Offerta web speciale".
- Risultati paginati a 20. **Tornando indietro da una scheda la paginazione torna a pagina 1**: per elaborare tutti conviene raccogliere le email e cercarle una per una.
- Card risultato: il click programmatico funziona sull'elemento `.col.cursor-pointer` dentro la `.q-card`.
- Pulsante flottante in basso: email e campagne di massa (non usare).

### Scheda fitboxer — `#/fitboxers/<id>` (verificato)
- Intestazione: nome, sigla, email, telefono.
- Schede (`[role=tab]`): Info, Offerte, Prenotazioni, Workout, Recompensas, Abbonamento (solo member), Ambassador, Dati di pagamento, Attività.
- **Info → Riassunto**: Livello, Casa, Medie, Engagement, `Ultimo allenamento` (testo relativo in spagnolo: "hace 8 días", "ayer"), `Totale allenamenti`, città, CAP, motivo d'iscrizione, data di nascita, genere.
- **Info → Timeline** (eventi in ordine inverso): `Web Offer` (prodotto e prezzo), `First Booking` (data lezione), `Debutant` (data prova: trainer → base per la conversion per trainer), `Member`/`Client` (piano), `Ultima sessione` (trainer, %), offerte attive (es. "SECOND CHANCE fino a …"), e i **commenti** (titolo + testo, con Modifica/Rimuovi).
- **Prenotazioni**: in alto a destra il contatore `Sessioni N` = **sessioni ancora disponibili** (per i Client). **Mostra prima 0 come valore provvisorio**: il 9/12 questo ha fatto risultare a zero una cliente che ne aveva 3. Leggerlo solo quando resta stabile. Cliccandolo si apre la finestra con pacchetto, `Disponibile x / y`, scadenza. In quella finestra ci sono "Regala" e "Rimuovi": **mai cliccarli**. Il contatore mostra 0 finché non ha caricato: aspettare che la tabella prenotazioni sia comparsa e poi ~1,5 s.
- **Dati di pagamento**: elenco pagamenti della persona.

### Aggiungere un commento (verificato con una prova reale)
1. Pulsante flottante in basso a destra (`more_horiz`).
2. Voce `comment` (prima voce del menu).
3. Finestra "Aggiungi un commento": input placeholder `Titolo`, input placeholder `Scrivi un commento...`.
4. Pulsante `Salva le modifiche`.
5. Conferma: toast "El comentario se ha añadido correctamente" e commento in cima alla Timeline con data e ora.

### Ordini — `#/orders` (verificato)
- Tab: Pagamenti, In programma oggi, Carrello abbandonato, Carte. Selettore mese/anno in alto.
- Colonne: Importo, Stato (`OK`, `Non pagato`, `In sospeso`, `Annullato`), Quando, Descrizione (prefisso lettera = tipo prodotto), Modalità, +Info, Sconto, Fitboxer (prefisso = sigla stato), Id transazione, Creato il. Anche qui virtual scroll.
- Il pulsante `CSV` risulta **disabilitato** per il nostro account: l'export non funziona, si legge la tabella.

### Altre pagine
- `#/schedule` palinsesto lezioni; `#/completed_sessions` sessioni fatte con trainer e potenza media; `#/gaming` classifiche; `#/freetrial` codici promo; `#/memberships` iscrizioni con colonne configurabili; `#/district` preferenze club, staff, listino.
- `#/invoices` non disponibile in Italia.

## Listino visto il 9/12 (Preferences → Prices)
Abbonamenti: Illimitato con impegno 115 €, 8 lezioni con impegno 105 €, 4 lezioni con impegno 90 €, Illimitato senza impegno 125 €, 8 lezioni senza impegno 115 €, 4 lezioni senza impegno 100 €. Carnet: 1 sessione 24 €, 5 → 110 €, 10 → 205 €, 20 → 385 €. Le quote reali degli iscritti possono essere più basse per offerte (es. SuperHot).

## Stranezze
- **Fuso orario**: tutte le date-ora degli eventi sono mostrate nel fuso del browser. Lanciare Playwright con `timezone_id="Europe/Rome"`.
- **Virtual scroll** in Engagement e Ordini: scorrere il contenitore e accumulare righe per chiave (email o id transazione).
- **Lingue miste** (IT/ES/EN) nelle etichette: cercare per testo con regex tolleranti.
- `get_page_text`/innerText a volte non include le righe della tabella virtualizzata: leggere le `td`.
- Gli id profilo hanno 24 caratteri esadecimali.
- Account presenti tra i Client da escludere: le due trainer e un account di prova (email reali solo nel `config.yaml` locale, che non va in git). Tenerli in `config.yaml` → `escludi_email`.
