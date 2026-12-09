"""Cosa scrivere su MyH4C per ogni task lavorata. Logica pura, testata in tests/test_sync.py.

Una task va riportata su MyH4C se Chiara ha premuto "Fatto", ha scelto un esito, ha scritto un commento
o ha fissato un richiamo, e non è ancora stata sincronizzata (la pagina azzera `sync` a ogni modifica,
così un aggiornamento dopo la sync produce un nuovo commento).
"""
from __future__ import annotations

from datetime import date, datetime

NOMI_SEZ = {"prova": "Prova", "followup": "Follow-up prova", "webofferta": "Web offer", "client": "Client",
            "carrello": "Carrello", "pagamento": "Pagamento", "inattivo": "Inattivo", "richiamo": "Richiamo"}
GG = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]


def da_sincronizzare(t: dict) -> bool:
    lavorata = bool(t.get("fatto")) or bool(t.get("esito")) or bool((t.get("commento") or "").strip()) \
        or bool(t.get("richiamo"))
    return lavorata and not t.get("sync")


def _quando(v) -> str:
    """'2026-12-09T10:32:00+01:00' o '2026-12-09 10:32' → '09/12 alle 10:32'."""
    if not v:
        return ""
    s = str(v).replace("T", " ")
    try:
        d = datetime.fromisoformat(s[:16])
        return f"{d:%d/%m} alle {d:%H:%M}"
    except ValueError:
        return s[:16]


def titolo(t: dict) -> str:
    sez = t.get("origine") if t.get("sez") == "richiamo" and t.get("origine") else t.get("sez")
    return f"Boost · {NOMI_SEZ.get(sez, sez)}"


def testo(t: dict, firma: str, aggiornamento: bool = False) -> str:
    parti = []
    if aggiornamento:
        parti.append("Aggiornamento.")
    if t.get("fatto"):
        q = _quando(t.get("fatto_alle"))
        parti.append(f"WhatsApp inviato da {firma}" + (f" il {q}" if q else "") + ".")
        msg = " ".join((t.get("msg") or "").split())
        if msg:
            parti.append(f"Messaggio: «{msg[:280]}{'…' if len(msg) > 280 else ''}»")
    if t.get("esito"):
        parti.append(f"Esito: {t['esito']}.")
    if (t.get("commento") or "").strip():
        parti.append(f"Note di {firma}: {t['commento'].strip()}")
    if t.get("richiamo"):
        d = date.fromisoformat(str(t["richiamo"])[:10])
        parti.append(f"Da ricontattare {GG[d.weekday()]} {d:%d/%m}.")
    return " ".join(parti)
