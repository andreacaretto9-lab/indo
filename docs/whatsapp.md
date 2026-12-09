# Agente WhatsApp serale

**Cosa fa:** ogni sera legge le chat WhatsApp del giorno con le persone gestite da Boost, le confronta con lo
storico della scheda MyH4C (commenti compresi) e, se è emerso qualcosa di nuovo (una decisione,
un'obiezione, un "risentiamoci venerdì"), propone un commento. Chiara lo approva, lo corregge o lo scarta
nella pagina; quelli approvati vanno su MyH4C con la sync della sera. Le date di richiamo trovate in chat
entrano nel calendario.

La parte di Boost è pronta (`src/boost/whatsapp.py`, tabelle `wa_messaggi` e `commenti_agente`,
sezione "Da WhatsApp" nella pagina). **Manca la fonte dei messaggi**, ed è la parte delicata.

## Il problema: leggere i messaggi

Quello che so con certezza:
- L'app WhatsApp (normale o Business) **non ha un'API** per leggere le chat.
- La **WhatsApp Business Platform (Cloud API)** di Meta manda a un nostro indirizzo (webhook) ogni
  messaggio che arriva al numero collegato. È la strada ufficiale.

Quello che va verificato prima di scegliere (non ho dati certi):
- **Coexistence**: Meta ha introdotto la possibilità di usare lo stesso numero sia nell'app WhatsApp Business
  (Chiara continua a scrivere dal telefono come oggi) sia nella Cloud API, collegandolo tramite un partner
  (BSP) con l'"Embedded Signup". In questo caso anche i messaggi che Chiara manda dall'app arrivano al
  webhook (eventi "echo"). Da verificare: disponibilità per il nostro numero, requisiti, quale partner,
  storico chat importato, formato esatto degli eventi echo.
- **Costi**: ricevere messaggi via webhook non dovrebbe costare nulla; i costi Meta sono sui messaggi
  inviati tramite API (con listino per categoria e paese). Da verificare come vengono conteggiati quelli
  mandati dall'app in coexistence e l'eventuale canone del partner.
- **Privacy**: le chat contengono dati personali dei soci. Serve aggiornare l'informativa del club.

## Opzioni

| Opzione | Come | Pro | Contro |
|---|---|---|---|
| **A. Cloud API + coexistence** (consigliata, se disponibile) | collegare il numero del club tramite un partner Meta; la funzione `supabase/functions/whatsapp-webhook` salva i messaggi in `wa_messaggi`; `config.yaml` → `whatsapp.fonte: supabase` | ufficiale, automatica, Chiara continua a usare il telefono | setup con Meta/partner, eventuali costi da verificare |
| B. Cloud API su un numero nuovo | numero dedicato solo all'API | ufficiale | Chiara non può più usare l'app su quel numero: servirebbe una casella web per rispondere; i soci hanno il numero vecchio |
| C. Automazione di WhatsApp Web (librerie non ufficiali) | un browser che legge web.whatsapp.com | nessun costo | **sconsigliata**: viola i termini di WhatsApp, rischio di blocco del numero del club |
| D. Manuale | Chiara incolla nella pagina le risposte importanti | zero setup | è lavoro in più, proprio quello che Boost vuole togliere |

Per provare l'agente senza fonte: `whatsapp.fonte: cartella` e un file `whatsapp-inbox/AAAA-MM-GG.json`
con i messaggi (formato in testa a `src/boost/whatsapp.py`).

## Come decide l'agente (senza sprechi)

1. Raggruppa i messaggi del giorno per telefono (ultime 9 cifre).
2. Salta le chat in cui ha scritto solo il club (il "Fatto" della task basta già).
3. Salta i numeri che non corrispondono a una task di Boost (non sono "clienti gestiti").
4. Apre la scheda MyH4C e legge la Timeline aggiornata + i commenti Boost non ancora sincronizzati.
5. Chiede a Claude se c'è un'informazione nuova; se sì, crea la proposta.

In modalità `automatico` le proposte sono già approvate e vanno su MyH4C la sera stessa. Consiglio di
partire con `proposta` per qualche settimana e controllare la qualità.

## Attivazione della funzione webhook (opzione A)

```bash
supabase functions deploy whatsapp-webhook --no-verify-jwt
supabase secrets set WA_VERIFY_TOKEN=<stringa a scelta> WA_APP_SECRET=<app secret Meta>
```
Poi nella configurazione webhook dell'app Meta: URL `https://<progetto>.supabase.co/functions/v1/whatsapp-webhook`,
stesso verify token, iscrizione ai campi `messages` (e agli echo dei messaggi dell'app, se in coexistence).
