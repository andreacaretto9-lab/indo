"""python -m boost [login|morning|prove|clients|evening|anteprima EMAIL [SEZ]]"""
from __future__ import annotations

import sys
import traceback
from datetime import date, datetime, timedelta

from . import cadenze as K
from . import scrape as S
from . import store
from . import sync as Y
from . import tasks as T
from .browser import goto, is_logged_in, open_myh4c
from .comments import CommentoNonSalvato, scrivi_commento
from .config import cfg


def _blocco(nome: str, fn) -> list[dict]:
    """Un blocco rotto non deve fermare gli altri."""
    try:
        r = fn()
        print(f"{nome}: {len(r)} in lista")
        return r
    except Exception:  # noqa: BLE001
        print(f"ERRORE in {nome}:\n{traceback.format_exc()}")
        return []


def login():
    with open_myh4c(headless=False) as page:
        goto(page, "dashboard")
        input("Fai il login a MyH4C nella finestra aperta, poi premi Invio qui… ")
        print("OK, sessione salvata" if is_logged_in(page) else "Login non riuscito")


def _crea(page, oggi: date, bozze: list[dict], sessioni_sett: list[dict]) -> int:
    """Percorsi → richiami → tetto → storico/AI → salvataggio."""
    regole = cfg()["regole"]
    attivi = store.percorsi()
    ids = sorted({K.id_percorso(b["sez"], K.chiave_persona(b.get("email"), b.get("pid"), b.get("nome"))) for b in bozze})
    noti = {p["id"]: p for p in store.percorsi(ids)}
    bozze = T.applica_percorsi(bozze, noti, oggi) + T.bozze_richiami(attivi, oggi)
    oggi_si, rimandate = K.pianifica(bozze, oggi, regole.get("tetto_task_giorno", 30), regole)
    if rimandate:
        print(f"Tetto di {regole.get('tetto_task_giorno')} task: {len(rimandate)} rimandate a domani")
    finali, per_sez = [], {}
    for b in oggi_si:
        b = T.arricchisci(page, b, sessioni_sett)
        per_sez[b["sez"]] = per_sez.get(b["sez"], -1) + 1
        finali.append(T._finalizza(oggi, b, per_sez[b["sez"]]))
    store.upsert_tasks(finali)
    nuovi = [b["_percorso"] for b in oggi_si if b.get("_percorso") and b["sez"] != "richiamo"
             and not b["_percorso"].get("ultimo_contatto") and b["_percorso"].get("tentativi", 0) == 0]
    store.salva_percorsi(nuovi)
    return len(finali)


def morning():
    oggi = date.today()
    with open_myh4c() as page:
        if not is_logged_in(page):
            sys.exit("Sessione MyH4C scaduta: esegui `python -m boost login`")
        soci = _blocco("engagement", lambda: S.engagement(page))
        per_nome = {s["nome"].lower(): s for s in soci}
        sessioni_oggi = _blocco("sessioni di oggi", lambda: S.sessioni_giorno(page, oggi))
        prenotati_oggi = {p["email"]: s["ora"] for s in sessioni_oggi for p in s["partecipanti"]}
        sessioni_sett = _blocco("posti nelle prossime lezioni", lambda: S.sessioni_settimana(page))
        bozze = []
        bozze += _blocco("prove dei prossimi giorni", lambda: T.bozze_prove(page, oggi))
        bozze += _blocco("dopo la prova di oggi", lambda: T.bozze_dopo_prova_di_oggi(sessioni_oggi))
        bozze += _blocco("follow-up prove", lambda: T.bozze_followup(page, oggi))
        bozze += _blocco("web offer", lambda: T.bozze_web_offer(page, oggi))
        bozze += _blocco("pagamenti/carrelli", lambda: T.bozze_pagamenti_e_carrelli(page, oggi, per_nome))
        bozze += _blocco("inattivi", lambda: (goto(page, "dashboard/engagement", wait_text="Fitboxers List"),
                                              T.bozze_inattivi(page, oggi, soci, prenotati_oggi))[1])
        if (oggi.toordinal() % cfg()["regole"]["client_ogni_giorni"]) == 0:
            bozze += _blocco("client", lambda: T.bozze_client(page, oggi))
        n = _crea(page, oggi, bozze, sessioni_sett)
    print(f"Totale: {n} task salvate per {oggi}")


def prove():
    """Da lanciare anche nel primo pomeriggio: aggiunge le prove prenotate dopo il giro delle 7."""
    oggi = date.today()
    with open_myh4c() as page:
        n = _crea(page, oggi, _blocco("prove dei prossimi giorni", lambda: T.bozze_prove(page, oggi)), [])
    print(f"prove: {n} task (quelle già presenti non vengono duplicate)")


def clients():
    oggi = date.today()
    with open_myh4c() as page:
        n = _crea(page, oggi, _blocco("client", lambda: T.bozze_client(page, oggi)), [])
    print(f"client: {n} task")


def aggiorna_percorsi(oggi: date) -> None:
    """Sera: con le task lavorate degli ultimi 3 giorni aggiorna i percorsi (idempotente)."""
    regole = cfg()["regole"]
    tasks = []
    for i in range(3, -1, -1):
        tasks += store.task_del_giorno((oggi - timedelta(days=i)).isoformat())
    lavorate = [t for t in tasks if (t.get("fatto") or t.get("esito") or t.get("richiamo"))
                and not (t["sez"] == "inattivo" and any("Rientra oggi" in x for x in t.get("tag") or []))]
    if not lavorate:
        return
    def pid_di(t):
        sez = t.get("origine") if t["sez"] == "richiamo" else t["sez"]
        return K.id_percorso(sez, K.chiave_persona(t.get("email") or None, t.get("pid"), t.get("nome")))
    noti = {p["id"]: p for p in store.percorsi(sorted({pid_di(t) for t in lavorate}))}
    for t in lavorate:
        pid_ = pid_di(t)
        p = noti.get(pid_)
        if p is None:
            if t["sez"] in K.SEZ_SENZA_CADENZA and not t.get("richiamo"):
                continue  # prova senza richiamo: nessun percorso
            sez = t.get("origine") if t["sez"] == "richiamo" else t["sez"]
            p = K.nuovo_percorso(sez, date.fromisoformat(t["giorno"]), email=t.get("email") or None,
                                 pid=t.get("pid"), nome=t.get("nome"), tel=t.get("tel"))
        noti[pid_] = K.aggiorna_dopo_task(p, t, regole)
    store.salva_percorsi(list(noti.values()))
    print(f"Percorsi aggiornati: {len(noti)}")


def evening():
    oggi = date.today()
    firma = cfg()["club"]["firma"]
    _blocco("percorsi", lambda: (aggiorna_percorsi(oggi), [])[1])

    da_fare = [t for t in store.task_lavorate_non_sincronizzate() if Y.da_sincronizzare(t)]
    agente = store.commenti_agente_da_sincronizzare()
    fonte_wa = cfg().get("whatsapp", {}).get("fonte", "nessuna")
    print(f"Task da riportare su MyH4C: {len(da_fare)}")
    with open_myh4c() as page:
        if not is_logged_in(page):
            sys.exit("Sessione MyH4C scaduta: esegui `python -m boost login`")
        if fonte_wa != "nessuna":
            from . import whatsapp
            _blocco("agente WhatsApp", lambda: [None] * whatsapp.esegui(page, oggi))
            if cfg()["whatsapp"].get("modalita") == "automatico":
                agente = store.commenti_agente_da_sincronizzare()

        for t in da_fare:
            if not (t.get("pid") or t.get("email")):
                store.segna(t["id"], sync_errore="manca id profilo ed email: commento da scrivere a mano")
                continue
            try:
                pid = scrivi_commento(page, Y.titolo(t), Y.testo(t, firma, aggiornamento=bool(t.get("sync_n"))),
                                      pid=t.get("pid"), email=t.get("email"))
                store.segna(t["id"], sync=datetime.now().astimezone().isoformat(), sync_errore=None, pid=pid,
                            sync_n=int(t.get("sync_n") or 0) + 1)
                print(f"OK  {t['nome']}")
            except (CommentoNonSalvato, Exception) as e:  # noqa: BLE001
                store.segna(t["id"], sync_errore=str(e)[:300])
                print(f"ERR {t['nome']}: {e}")

        for c in agente:
            try:
                testo = c["testo"] + (f" Esito: {c['esito']}." if c.get("esito") else "") + \
                    (f" Da ricontattare il {c['richiamo']}." if c.get("richiamo") else "")
                scrivi_commento(page, "Boost · WhatsApp", testo + f" (agente, ok {firma})", pid=c.get("pid"),
                                email=c.get("email"))
                store.segna_commento_agente(c["id"], sync=datetime.now().astimezone().isoformat(), sync_errore=None)
                if c.get("richiamo") and c.get("task_id"):
                    # il richiamo emerso in chat entra in calendario come se l'avesse fissato Chiara
                    store.segna(c["task_id"], richiamo=c["richiamo"])
                print(f"OK  WhatsApp {c['nome']}")
            except (CommentoNonSalvato, Exception) as e:  # noqa: BLE001
                store.segna_commento_agente(c["id"], sync_errore=str(e)[:300])
                print(f"ERR WhatsApp {c['nome']}: {e}")
    # i richiami arrivati dall'agente aggiornano subito i percorsi per domattina
    if agente:
        _blocco("percorsi (richiami da WhatsApp)", lambda: (aggiorna_percorsi(oggi), [])[1])


def anteprima(email: str, sez: str = "client"):
    """Prova sul campo della lettura dello storico: stampa profilo, riassunto e messaggio senza salvare nulla."""
    from . import ai
    from . import messages as M
    from . import profilo as P
    with open_myh4c() as page:
        S.apri_scheda(page, email=email)
        sch = S.leggi_scheda(page)
        pag = S.pagamenti_persona(page)
        orari = S.orari_persona(page)
        sett = S.sessioni_settimana(page)
    prof = P.costruisci(sch, pag, orari, sett, cfg()["club"])
    print("PAGAMENTI LETTI:", *pag, sep="\n  ")
    print("ORARI LETTI:", orari)
    print("SEGNALI:", *prof["segnali"], sep="\n  - ")
    base = {"client": M.client("", 1), "followup": M.followup("", 1), "inattivo": M.inattivo("", "-", False)}.get(sez, "")
    r = ai.personalizza(sez, "", "anteprima", base, prof, sch["timeline"], "")
    print(f"\nFONTE: {r['fonte']}\nRIASSUNTO:\n{r['contesto']}\n\nMESSAGGIO:\n{r['msg']}\nTAG: {r['tag']}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "morning"
    comandi = {"login": login, "morning": morning, "prove": prove, "clients": clients, "evening": evening,
               "anteprima": lambda: anteprima(*sys.argv[2:4])}
    comandi[cmd]()
