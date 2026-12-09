"""Agente serale WhatsApp: legge le chat del giorno con i soci gestiti da Boost e propone i commenti mancanti.

Da dove arrivano i messaggi (config `whatsapp.fonte`, dettagli in docs/whatsapp.md):
- "supabase": tabella `wa_messaggi`, riempita dalla funzione `supabase/functions/whatsapp-webhook`
  (WhatsApp Business Platform / Cloud API). È la strada ufficiale.
- "cartella": file JSON in `whatsapp.cartella`, uno per giorno (`AAAA-MM-GG.json`), formato:
  [{"tel": "+39...", "nome": "...", "ora": "18:02", "da": "cliente"|"club", "testo": "..."}]
  Serve per provare l'agente o per collegare un'altra fonte senza toccare il codice.
- "nessuna": l'agente non gira.

L'agente non scrive mai direttamente su MyH4C: crea righe in `commenti_agente`. In modalità "proposta"
aspettano l'ok di Chiara nella pagina; in "automatico" sono già approvate e la sync le riporta stasera.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

from . import ai
from . import richiami as R
from . import store
from .config import ROOT, cfg


def cifre(tel: str) -> str:
    """Ultime 9 cifre: abbastanza per riconoscere un cellulare italiano senza badare a +39, spazi, zeri."""
    return re.sub(r"\D", "", tel or "")[-9:]


def messaggi_del_giorno(giorno: date) -> list[dict]:
    fonte = cfg().get("whatsapp", {}).get("fonte", "nessuna")
    if fonte == "cartella":
        f = (ROOT / cfg()["whatsapp"].get("cartella", "whatsapp-inbox")) / f"{giorno.isoformat()}.json"
        f = Path(f)
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    if fonte == "supabase":
        return [{"tel": r["tel"], "nome": r.get("nome_profilo"), "da": r["direzione"],
                 "ora": str(r["ricevuto_il"])[11:16], "testo": r.get("testo") or ""}
                for r in store.wa_messaggi_del_giorno(giorno.isoformat())]
    return []


def raggruppa(messaggi: list[dict]) -> dict[str, list[dict]]:
    chat = defaultdict(list)
    for m in messaggi:
        if (m.get("testo") or "").strip() and cifre(m.get("tel")):
            chat[cifre(m["tel"])].append(m)
    for v in chat.values():
        v.sort(key=lambda m: m.get("ora") or "")
    return chat


def solo_risposte_del_club(chat: list[dict]) -> bool:
    return all(m.get("da") == "club" for m in chat)


def esegui(page, giorno: date) -> int:
    """Ritorna il numero di commenti proposti. `page` serve per leggere lo storico aggiornato in MyH4C."""
    from .scrape import apri_scheda, leggi_scheda  # import qui: i test della parte pura non richiedono Playwright

    modalita = cfg().get("whatsapp", {}).get("modalita", "proposta")
    proposti = 0
    for tel9, chat in raggruppa(messaggi_del_giorno(giorno)).items():
        if solo_risposte_del_club(chat):
            continue  # il socio non ha risposto: il "Fatto" della task basta
        task = store.task_per_telefono(tel9)
        if not task:
            continue  # non è un cliente gestito da Boost
        t = task[0]
        if not (t.get("pid") or t.get("email")):
            continue
        try:
            pid = apri_scheda(page, pid=t.get("pid"), email=t.get("email"))
            timeline = leggi_scheda(page)["timeline"]
        except Exception as e:  # noqa: BLE001
            print(f"  WhatsApp: scheda non letta per {t['nome']}: {e}")
            continue
        # anche i commenti di Boost non ancora sincronizzati contano come storico
        timeline = "\n".join(f"[Boost {x['giorno']}] {x.get('esito') or ''} {x.get('commento') or ''}"
                             for x in store.ultime_task_persona(t["email"]) if x.get("commento")) + "\n" + timeline
        r = ai.valuta_chat(t["nome"], timeline, chat, giorno.isoformat())
        if not r or not r.get("serve_commento") or not r.get("testo", "").strip():
            continue
        richiamo = r.get("richiamo") or None
        if not richiamo:
            d = R.trova_richiamo(" ".join(m["testo"] for m in chat if m.get("da") == "cliente"), giorno)
            richiamo = d.isoformat() if d else None
        store.salva_commento_agente({
            "id": f"{giorno:%Y%m%d}-{tel9}", "giorno": giorno.isoformat(), "task_id": t["id"], "nome": t["nome"],
            "email": t.get("email"), "pid": pid, "testo": r["testo"].strip(), "esito": r.get("esito") or "",
            "richiamo": richiamo, "motivo": r.get("motivo", ""),
            "stato": "approvato" if modalita == "automatico" else "proposta",
            "creato_il": datetime.now().astimezone().isoformat(),
        })
        proposti += 1
        print(f"  WhatsApp: commento {'pronto' if modalita == 'automatico' else 'proposto'} per {t['nome']}")
    return proposti
