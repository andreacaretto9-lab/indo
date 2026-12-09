"""Percorsi di ricontatto: quando ricontattare una persona e quando lasciarla andare.

Un "percorso" è la storia dei contatti di una persona per un motivo (sez): follow-up prova, carrello, ecc.
Vive nella tabella `percorsi` su Supabase. Tutto qui è logica pura (niente browser, niente rete): è testata
in tests/test_cadenze.py. Le regole sono spiegate in docs/cadenze.md.
"""
from __future__ import annotations

from datetime import date, timedelta

SEZ_SENZA_CADENZA = {"prova"}          # una sola volta, nessun ricontatto automatico
NON_RIMANDABILI = {"prova", "richiamo"}  # non slittano mai per il tetto giornaliero

ESITI_CHIUSURA = {"Iscritto / sistemato": "successo", "Non interessato": "non interessato"}


def chiave_persona(email: str | None = None, pid: str | None = None, nome: str | None = None) -> str:
    """Identità stabile: email (unica in MyH4C), poi id profilo, poi nome (ultima spiaggia: omonimi)."""
    if email:
        return email.strip().lower()
    if pid:
        return "pid:" + pid
    return "nome:" + " ".join((nome or "?").lower().split())


def id_percorso(sez: str, chiave: str) -> str:
    return f"{sez}|{chiave}"


def nuovo_percorso(sez: str, oggi: date, *, email=None, pid=None, nome=None, tel=None) -> dict:
    chiave = chiave_persona(email, pid, nome)
    return {"id": id_percorso(sez, chiave), "sez": sez, "chiave": chiave, "email": email, "pid": pid, "nome": nome,
            "tel": tel, "inizio": oggi.isoformat(), "tentativi": 0, "ultimo_contatto": None,
            "prossimo": oggi.isoformat(), "stato": "attivo", "forzato": False, "motivo": None, "nota": None}


def _d(v) -> date | None:
    if v is None or v == "":
        return None
    return v if isinstance(v, date) else date.fromisoformat(str(v)[:10])


def da_riaprire(p: dict, oggi: date, dopo_giorni: int) -> bool:
    """Un percorso chiuso o parcheggiato da molto tempo può ricominciare (es. inattivo di nuovo dopo 3 mesi)."""
    if p["stato"] == "attivo":
        return False
    rif = _d(p.get("ultimo_contatto")) or _d(p.get("inizio"))
    return rif is not None and (oggi - rif).days >= dopo_giorni


def decidi(p: dict | None, sez: str, oggi: date, cfg_regole: dict, **persona) -> tuple[dict | None, bool]:
    """Per una persona che oggi è nella lista di `sez`: ritorna (percorso aggiornato o nuovo, serve_task_oggi).

    - nessun percorso → ne crea uno e la task è oggi (primo contatto)
    - percorso attivo con prossimo contatto ≤ oggi → task (se è in ritardo resta in lista finché non si fa)
    - percorso attivo non ancora scaduto, chiuso o parcheggiato → nessuna task
    - richiami forzati (data scelta da Chiara) sono gestiti da `richiami_di_oggi`, non qui
    """
    if p is not None and da_riaprire(p, oggi, cfg_regole.get("nuovo_percorso_dopo_giorni", 45)):
        p = None
    if p is None:
        return nuovo_percorso(sez, oggi, **persona), True
    if p["stato"] != "attivo" or p.get("forzato"):
        return p, False
    prossimo = _d(p.get("prossimo"))
    return p, prossimo is not None and prossimo <= oggi


def richiami_di_oggi(percorsi: list[dict], oggi: date) -> list[dict]:
    """Percorsi con un richiamo scelto da Chiara che scade oggi (o è scaduto e non ancora fatto)."""
    return [p for p in percorsi if p["stato"] == "attivo" and p.get("forzato") and _d(p.get("prossimo"))
            and _d(p["prossimo"]) <= oggi]


def aggiorna_dopo_task(p: dict, task: dict, cfg_regole: dict) -> dict:
    """Sera: aggiorna il percorso con quello che Chiara ha fatto sulla task del giorno.

    task: fatto, esito, richiamo (data AAAA-MM-GG o vuoto), giorno, commento, sez, origine.
    """
    p = dict(p)
    giorno = _d(task["giorno"])
    contattato = bool(task.get("fatto")) or bool(task.get("esito"))
    richiamo = _d(task.get("richiamo"))

    if not contattato and not richiamo:
        return p  # non fatta: il percorso resta com'era e la task ricompare domani come "in ritardo"

    # idempotente: la sera rilegge le task degli ultimi giorni; una task più vecchia dell'ultimo contatto
    # registrato è già stata contata, e la stessa task riletta non conta due volte
    ultimo = _d(p.get("ultimo_contatto"))
    if ultimo and giorno < ultimo:
        return p
    if contattato and ultimo != giorno:
        p["tentativi"] = int(p.get("tentativi") or 0) + 1
    if contattato:
        p["ultimo_contatto"] = giorno.isoformat()
    if (task.get("commento") or "").strip():
        p["nota"] = task["commento"].strip()[:500]

    esito = task.get("esito") or ""
    if esito in ESITI_CHIUSURA and not richiamo:
        p.update(stato="chiuso", motivo=ESITI_CHIUSURA[esito], prossimo=None, forzato=False)
        return p

    if richiamo and richiamo > giorno:
        p.update(stato="attivo", prossimo=richiamo.isoformat(), forzato=True, motivo=None)
        return p
    if esito == "Richiamare":
        n = int(cfg_regole.get("richiamo_default_giorni", 2))
        p.update(stato="attivo", prossimo=(giorno + timedelta(days=n)).isoformat(), forzato=True, motivo=None)
        return p

    sez = task.get("origine") if task.get("sez") == "richiamo" else task.get("sez", p["sez"])
    intervalli = (cfg_regole.get("cadenze", {}).get(sez) or {}).get("intervalli", [])
    if sez in SEZ_SENZA_CADENZA:
        intervalli = []
    # tentativi già fatti in questo percorso, contando solo i contatti "di cadenza"
    idx = p["tentativi"] - 1
    if idx < len(intervalli):
        p.update(stato="attivo", prossimo=(giorno + timedelta(days=intervalli[idx])).isoformat(), forzato=False)
    else:
        p.update(stato="parcheggiato", motivo="ricontatti esauriti", prossimo=None, forzato=False)
    return p


def pianifica(task: list[dict], oggi: date, tetto: int, cfg_regole: dict) -> tuple[list[dict], list[dict]]:
    """Ordina le task del giorno e applica il tetto. Ritorna (oggi, rimandate).

    Prima prove e richiami (mai rimandati), poi per priorità di sezione, poi chi è in ritardo da più giorni,
    poi i primi contatti prima dei successivi. Le rimandate non vanno perse: il loro percorso resta scaduto
    e domani vengono ripescate.
    """
    cad = cfg_regole.get("cadenze", {})

    def chiave(t):
        fisso = 0 if t["sez"] in NON_RIMANDABILI else 1
        prio = (cad.get(t["sez"]) or {}).get("priorita", 9)
        ritardo = int(t.get("_ritardo") or 0)
        return (fisso, prio, -ritardo, int(t.get("tentativo") or 0))

    ordinate = sorted(task, key=chiave)
    fisse = [t for t in ordinate if t["sez"] in NON_RIMANDABILI]
    altre = [t for t in ordinate if t["sez"] not in NON_RIMANDABILI]
    posto = max(0, tetto - len(fisse))
    return fisse + altre[:posto], altre[posto:]
