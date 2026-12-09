"""Claude legge lo storico della persona e scrive riassunto + messaggio. Se qualcosa va storto: template.

Privacy: a Claude mandiamo solo il nome di battesimo, la sezione, i segnali calcolati e il testo della
Timeline (commenti compresi). Mai telefono, email o id profilo. Vedi docs/storico-e-ai.md.
"""
from __future__ import annotations

import json
import logging
import re

from .config import cfg

log = logging.getLogger(__name__)

SCHEMA_TASK = {
    "type": "object",
    "properties": {
        "riassunto": {"type": "array", "items": {"type": "string"},
                      "description": "Esattamente 3 righe brevi per Chiara"},
        "messaggio": {"type": "string"},
        "tag": {"type": "array", "items": {"type": "string"}, "description": "0-2 etichette brevi"},
    },
    "required": ["riassunto", "messaggio", "tag"],
    "additionalProperties": False,
}

SCHEMA_WA = {
    "type": "object",
    "properties": {
        "serve_commento": {"type": "boolean"},
        "testo": {"type": "string", "description": "Commento per la scheda MyH4C, vuoto se non serve"},
        "esito": {"type": "string", "enum": ["", "Risposto", "Iscritto / sistemato", "Non risponde",
                                             "Non interessato", "Richiamare"]},
        "richiamo": {"type": "string", "description": "AAAA-MM-GG se la persona ha indicato quando risentirsi, altrimenti vuoto"},
        "motivo": {"type": "string", "description": "Una riga per Chiara: perché serve (o non serve) il commento"},
    },
    "required": ["serve_commento", "testo", "esito", "richiamo", "motivo"],
    "additionalProperties": False,
}

SISTEMA_TASK = """Aiuti Chiara, club manager di {club} ({indirizzo}), a contattare i soci su WhatsApp.
Ricevi: il motivo del contatto, un messaggio-base già approvato, i segnali estratti dallo storico e la Timeline
della scheda MyH4C (eventi e commenti dello staff, i più recenti in alto; alcune etichette sono in spagnolo).

Scrivi:
- "riassunto": 3 righe brevi per Chiara. Riga 1: chi è e a che punto è (stato, ultimo allenamento, acquisti).
  Riga 2: cosa dicono i commenti precedenti (obiezioni, promesse, preferenze). Riga 3: cosa proporre oggi e perché.
- "messaggio": il messaggio WhatsApp da mandare, in italiano, tono caldo e diretto, al massimo 450 caratteri,
  firmato implicitamente da Chiara come nel messaggio-base (presentati come "{firma} di {club}").
  Parti dal messaggio-base ma adattalo allo storico: riprendi esplicitamente quello che la persona ha detto
  nei commenti precedenti, se è utile.
- "tag": 0-2 etichette brevissime (es. "Compra singole", "Decide col gruppo").

Regole:
- Usa solo fatti presenti nei dati. Non inventare prezzi, offerte, orari o posti liberi: se un segnale dà un
  numero, puoi usarlo così com'è; altrimenti non citare numeri.
- Se compra sempre sessioni singole, proponi il carnet da 10 con il risparmio indicato nei segnali.
- Se decide insieme ad altre persone, chiedi cosa hanno deciso e proponi di venire insieme.
- Se nei commenti c'è un problema fisico, un lutto o un motivo delicato, niente vendita: chiedi come sta.
- Se un commento recente dice che la persona non vuole essere contattata, scrivi un messaggio vuoto ("")
  e spiegalo nella riga 3 del riassunto.
- Niente emoji oltre a una (🥊 o 💪) e niente punti esclamativi a raffica."""

SISTEMA_WA = """Sei l'assistente serale di Chiara, club manager di {club}. Per un socio ricevi:
lo storico della sua scheda MyH4C (Timeline con i commenti dello staff) e la conversazione WhatsApp di oggi
tra il club e il socio. Decidi se lo storico è già aggiornato rispetto a quello che è emerso oggi.

Serve un commento solo se nella chat di oggi c'è un'informazione nuova e utile per il prossimo contatto
(decisione, obiezione, disponibilità, data in cui risentirsi, problema, richiesta) che nello storico non c'è.
Saluti, conferme di prenotazione già registrate o messaggi senza risposta non richiedono commenti.

Se serve, "testo" è un commento breve (massimo 300 caratteri) in terza persona, fattuale, senza giudizi,
es. "Dice che decide con le amiche entro venerdì; preferisce le lezioni serali.".
"richiamo" è una data AAAA-MM-GG solo se il socio ha indicato quando risentirsi (oggi è {oggi}).
Non copiare dati personali sensibili (salute, famiglia) oltre allo stretto necessario per il prossimo contatto."""


def _client():
    import anthropic  # import qui: senza la libreria Boost funziona lo stesso con i template
    return anthropic.Anthropic()


def _chiama(sistema: str, utente: str, schema: dict, max_tokens: int = 8000) -> dict | None:
    c = cfg().get("ai", {})
    if not c.get("attivo"):
        return None
    try:
        import anthropic
        risposta = _client().beta.messages.create(
            model=c.get("modello", "claude-opus-5-5"),
            max_tokens=max_tokens,
            system=sistema,
            messages=[{"role": "user", "content": utente}],
            output_config={"effort": c.get("effort", "low"), "format": {"type": "json_schema", "schema": schema}},
            # se il modello rifiuta, l'API riprova da sola su un modello di riserva
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except anthropic.APIStatusError as e:
        log.warning("Claude ha risposto con errore %s: uso il template", e.status_code)
        return None
    except anthropic.APIConnectionError:
        log.warning("Claude non raggiungibile: uso il template")
        return None
    if risposta.stop_reason in ("refusal", "max_tokens"):
        log.warning("Claude: stop_reason=%s, uso il template", risposta.stop_reason)
        return None
    testo = next((b.text for b in risposta.content if b.type == "text"), "")
    try:
        return json.loads(testo)
    except json.JSONDecodeError:
        log.warning("Claude: JSON non valido, uso il template")
        return None


def _pulisci_timeline(t: str, max_car: int = 6000) -> str:
    """Toglie email, telefoni e id dalla Timeline prima di mandarla fuori."""
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[email]", t or "")
    t = re.sub(r"\+?\d[\d ]{8,}\d", "[telefono]", t)
    t = re.sub(r"\b[0-9a-f]{24}\b", "[id]", t)
    t = re.sub(r"\b(Modifica|Rimuovi|edit|delete)\b", "", t)
    t = re.sub(r"\n\s*\n+", "\n", t)
    return t.strip()[:max_car]


def personalizza(sez: str, nome: str, motivo: str, msg_base: str, profilo: dict, timeline: str,
                 contesto_base: str) -> dict:
    """Ritorna {contesto, msg, tag, fonte}. fonte = 'ai' o 'template'."""
    fallback = {"contesto": contesto_base + (("\n" + " ".join(profilo["segnali"])) if profilo.get("segnali") else ""),
                "msg": msg_base, "tag": [], "fonte": "template"}
    c = cfg()
    if not c.get("ai", {}).get("attivo"):
        return fallback
    if c["ai"].get("solo_con_storico", True) and not profilo.get("ha_storico"):
        return fallback
    club = c["club"]
    sistema = SISTEMA_TASK.format(club=club["nome"], indirizzo=club["indirizzo"], firma=club["firma"])
    utente = json.dumps({
        "nome": (nome or "").split()[0].capitalize() if nome else "",
        "sezione": sez,
        "motivo_contatto": motivo,
        "messaggio_base": msg_base,
        "segnali": profilo.get("segnali", []),
        "fatti": profilo.get("fatti", {}),
        "timeline": _pulisci_timeline(timeline),
    }, ensure_ascii=False, indent=1)
    r = _chiama(sistema, utente, SCHEMA_TASK)
    if not r or not isinstance(r.get("riassunto"), list):
        return fallback
    messaggio = r.get("messaggio", "")
    if messaggio == "":
        msg = ""  # lo storico dice di non contattare: Chiara lo vede nel riassunto
    else:
        msg = messaggio.strip() or msg_base
    return {"contesto": "\n".join(x.strip() for x in r["riassunto"][:3] if x.strip()) or fallback["contesto"],
            "msg": msg,
            "tag": [x for x in r.get("tag", [])[:2] if x], "fonte": "ai"}


def valuta_chat(nome: str, timeline: str, chat: list[dict], oggi: str) -> dict | None:
    """Agente WhatsApp: serve un commento? chat = [{ora, da: 'club'|'cliente', testo}]."""
    c = cfg()
    sistema = SISTEMA_WA.format(club=c["club"]["nome"], oggi=oggi)
    utente = json.dumps({
        "nome": (nome or "").split()[0].capitalize() if nome else "",
        "storico": _pulisci_timeline(timeline),
        "chat_di_oggi": [{"ora": m.get("ora"), "da": m.get("da"), "testo": _pulisci_timeline(m.get("testo", ""), 1000)}
                         for m in chat],
    }, ensure_ascii=False, indent=1)
    return _chiama(sistema, utente, SCHEMA_WA, max_tokens=2000)
