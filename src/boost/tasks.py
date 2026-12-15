"""Dalle letture di MyH4C alle task del giorno, secondo docs/regole-task.md e docs/cadenze.md.

Flusso del mattino:
1. ogni sezione produce delle "bozze" (chi è nella lista oggi, con messaggio da template);
2. i percorsi (tabella `percorsi`) decidono chi va contattato oggi e chi no (cadenze, parcheggiati);
3. si aggiungono i richiami fissati da Chiara in calendario;
4. il tetto giornaliero rimanda le eccedenti a domani;
5. solo per le task rimaste si legge lo storico completo (commenti, acquisti, orari) e Claude
   personalizza riassunto e messaggio.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from datetime import date, timedelta

from playwright.sync_api import Page

from . import ai
from . import cadenze as K
from . import messages as M
from . import profilo as P
from . import scrape as S
from .config import cfg, escluso
from .dates import MESI, fmt_gm

GIORNI_IT = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]


def _slug(nome: str) -> str:
    s = unicodedata.normalize("NFKD", (nome or "x").split()[-1].lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", s) or "x"


def _bozza(sez: str, nome: str, **kw) -> dict:
    return {"sez": sez, "nome": nome, "tag": [], "contesto": "", "msg": "", "email": "", "pid": None, "tel": "",
            "_motivo": "", **kw}


def _finalizza(giorno: date, b: dict, ordine: int) -> dict:
    """Id stabile: AAAAMMGG-sez-cognome-xxxx (xxxx dall'identità, per non confondere gli omonimi)."""
    chiave = K.chiave_persona(b.get("email"), b.get("pid"), b.get("nome"))
    h = hashlib.sha1(chiave.encode()).hexdigest()[:4]
    t = {k: v for k, v in b.items() if not k.startswith("_")}
    t.update(id=f"{giorno:%Y%m%d}-{b['sez']}-{_slug(b['nome'])}-{h}", giorno=giorno.isoformat(), ordine=ordine)
    return t


# ---------------------------------------------------------------- prove (il giorno lavorativo prima)
def giorni_prove(oggi: date) -> list[date]:
    """Giorni di cui preparare le prove oggi: domani, più i giorni successivi se nel mezzo Chiara non lavora.
    Es. con giorni_senza_reception = [domenica], il sabato prepara domenica e lunedì."""
    chiusi = {g.lower() for g in cfg()["club"].get("giorni_senza_reception", [])}
    out, d = [], oggi + timedelta(days=1)
    while True:
        out.append(d)
        if GIORNI_IT[d.weekday()] not in chiusi or len(out) >= 3:
            break
        d += timedelta(days=1)
    return out


def bozze_prove(page: Page, oggi: date) -> list[dict]:
    out = []
    for g in giorni_prove(oggi):
        quando = "domani" if g == oggi + timedelta(days=1) else GIORNI_IT[g.weekday()]
        for s in S.sessioni_giorno(page, g):
            for p in s["partecipanti"]:
                if p["sigla"] != "F":
                    continue
                out.append(_bozza("prova", p["nome"], email=p["email"], tag=[f"Prova {quando} ore {s['ora']}"],
                                  contesto=f"Prima sessione {quando} {fmt_gm(g)} alle {s['ora']}.",
                                  msg=M.prova(p["nome"], s["ora"], quando),
                                  _motivo=f"confermare la prova di {quando} alle {s['ora']}"))
    return out


def bozze_dopo_prova_di_oggi(sessioni_oggi: list[dict]) -> list[dict]:
    """Primo follow-up (entro 3 ore dalla prova): chi fa la prova oggi. Il percorso poi continua con deb_no."""
    out = []
    for s in sessioni_oggi:
        for p in s["partecipanti"]:
            if p["sigla"] != "F":
                continue
            out.append(_bozza("followup", p["nome"], email=p["email"],
                              tag=[f"Dopo la prova delle {s['ora']}", "Manda entro 3 ore"],
                              contesto=f"Fa la prova oggi alle {s['ora']}: scrivile/scrivigli dopo la lezione.",
                              msg=M.followup(p["nome"], 0), _motivo="chiedere com'è andata la prova di oggi"))
    return out


# ---------------------------------------------------------------- liste Summary
def bozze_followup(page: Page, oggi: date) -> list[dict]:
    intervalli = cfg()["regole"]["cadenze"]["followup"]["intervalli"]
    finestra = sum(intervalli) + 3
    out = []
    for d in S.lista_summary(page, "deb_no", oggi - timedelta(days=finestra), oggi):
        m = re.search(r"(\d{1,2}) (\w+) (\d{4}), (\d\d:\d\d)(?:: (.+))?", d["dettaglio"])
        if not m:
            continue
        data_prova = date(int(m.group(3)), MESI[m.group(2).lower()[:3]], int(m.group(1)))
        giorni = (oggi - data_prova).days
        out.append(_bozza("followup", d["nome"], email=d["email"], tag=[f"Prova di {giorni} giorni fa"],
                          contesto=f"Prova il {fmt_gm(data_prova)} con {m.group(5) or '—'}, non ha ancora acquistato.",
                          msg=M.followup(d["nome"], giorni), _giorni=giorni,
                          _motivo=f"convertire dopo la prova di {giorni} giorni fa"))
    return out


def bozze_web_offer(page: Page, oggi: date) -> list[dict]:
    return [_bozza("webofferta", d["nome"], email=d["email"], tag=[f"Web offer {d['evento'].split(',')[0].title()}"],
                   contesto="Ha comprato la prova online ma non l'ha ancora prenotata.",
                   msg=M.web_offer(d["nome"], []), _motivo="far prenotare la prova già pagata")
            for d in S.lista_summary(page, "wo_no", oggi - timedelta(days=30), oggi)]


# ---------------------------------------------------------------- Engagement
def bozze_inattivi(page: Page, oggi: date, soci: list[dict], prenotati_oggi: dict) -> list[dict]:
    r = cfg()["regole"]
    out = []
    candidati = [s for s in soci if s["giorni"] is not None and r["inattivi_min_giorni"] <= s["giorni"] <= r["inattivi_max_giorni"]]
    candidati.sort(key=lambda s: (0 if (s["mesi"] or 99) <= 3 else 1, s["giorni"]))
    for s in candidati:
        det = S.engagement_detail(page, s["email"])
        if det.get("prenotazioni", 0) > 0:
            ora = prenotati_oggi.get(s["email"])
            if not ora:
                continue  # ha già una prenotazione futura: nessuna task
            out.append(_bozza("inattivo", s["nome"], tel=s["tel"], email=s["email"], tag=[f"Rientra oggi alle {ora}"],
                              contesto=f"Ultima sessione {s['ultima_txt']}, prenotata oggi.",
                              msg=M.bentornato(s["nome"], ora), _senza_percorso=True,
                              _motivo="dare il bentornato e fissare le prossime sessioni"))
            continue
        nuovo = (s["mesi"] or 99) <= 3
        dal = fmt_gm(date.fromisoformat(s["ultima"]))
        out.append(_bozza("inattivo", s["nome"], tel=s["tel"], email=s["email"],
                          tag=[f"{s['giorni']} giorni senza allenarsi"] + (["Nuovo socio"] if nuovo else []),
                          contesto=f"Ultima sessione il {dal}. In palestra da {s['mesi']} mesi. "
                                   f"Abbonamento: {det.get('abbonamento', '')}.",
                          msg=M.inattivo(s["nome"], dal, nuovo), _motivo=f"riportare in palestra dopo {s['giorni']} giorni"))
    return out


# ---------------------------------------------------------------- Ordini
def bozze_pagamenti_e_carrelli(page: Page, oggi: date, soci_per_nome: dict) -> list[dict]:
    out = []
    pagamenti = S.ordini(page, "Pagamenti")
    for o in pagamenti:
        if o["stato"].lower() != "non pagato":
            continue
        s = soci_per_nome.get(o["fitboxer"].lower(), {})
        # APERTO (docs/regole-task.md): inattivo > 40 giorni con pagamento non riuscito. Per ora la task si crea.
        out.append(_bozza("pagamento", o["fitboxer"], tel=s.get("tel", ""), email=s.get("email", ""),
                          tag=[f"{o['importo']} · {o['descrizione']}"],
                          contesto=f"Pagamento del {o['quando']} non andato a buon fine.",
                          msg=M.pagamento(o["fitboxer"], o["importo"]), _motivo="sistemare il pagamento non riuscito"))
    completati = {o["fitboxer"].lower() for o in pagamenti if o["stato"].upper().startswith("OK")}
    visti = set()
    for o in S.ordini(page, "Carrello abbandonato"):
        k = o["fitboxer"].lower()
        if k in completati or k in visti or o["sigla"] == "L":
            continue
        visti.add(k)
        s = soci_per_nome.get(k, {})
        out.append(_bozza("carrello", o["fitboxer"], tel=s.get("tel", ""), email=s.get("email", ""), tag=[f"{o['importo']}"],
                          contesto=f"{o['descrizione']}: stato {o['stato']} ({o['quando']}).",
                          msg=M.carrello(o["fitboxer"], o["descrizione"].title()),
                          _motivo=f"concludere l'acquisto di {o['descrizione']}"))
        # TODO: se non è in Engagement, telefono ed email cercando il nome in Fitboxer (attenzione agli omonimi)
    return out


# ---------------------------------------------------------------- Client
def bozze_client(page: Page, oggi: date) -> list[dict]:
    r = cfg()["regole"]
    out = []
    for c in S.elenco_client(page):
        if escluso(c["email"]):
            continue
        pid = S.apri_scheda(page, email=c["email"])
        sch = S.leggi_scheda(page)
        n = S.sessioni_residue(page)
        if n is None:
            continue
        recente = sch["ultimo_giorni"] is not None and sch["ultimo_giorni"] <= r["client_zero_se_allenato_entro_giorni"]
        if not (1 <= n <= r["client_soglia_sessioni"] or (n == 0 and recente)):
            continue
        nome = re.sub(r"^star", "", c["testo"]).split(c["email"])[0].strip()
        out.append(_bozza("client", nome, tel=sch["tel"], email=c["email"], pid=pid,
                          tag=[f"{n} sessioni rimaste"] + (["Offerta web speciale"] if c["speciale"] else []),
                          contesto=f"Client con {n} sessioni disponibili. Ultimo allenamento: {sch['ultimo_txt']}.",
                          msg=M.client(nome, n), _motivo=f"rinnovo: le restano {n} sessioni del pacchetto"))
    return out


# ---------------------------------------------------------------- cadenze, richiami, tetto
def applica_percorsi(bozze: list[dict], percorsi_db: dict, oggi: date) -> list[dict]:
    """Bozze da fare oggi. Ognuna porta in `_percorso` il suo percorso (nuovo o esistente) da salvare."""
    r = cfg()["regole"]
    tenute, visti = [], set()
    for b in bozze:
        if b["sez"] in K.SEZ_SENZA_CADENZA or b.get("_senza_percorso"):
            tenute.append(b)
            continue
        chiave = K.chiave_persona(b.get("email"), b.get("pid"), b.get("nome"))
        pid_ = K.id_percorso(b["sez"], chiave)
        if pid_ in visti:
            continue  # stessa persona due volte nella stessa sezione (es. prova oggi + lista deb_no)
        visti.add(pid_)
        p, serve = K.decidi(percorsi_db.get(pid_), b["sez"], oggi, r, email=b.get("email") or None,
                            pid=b.get("pid"), nome=b["nome"], tel=b.get("tel"))
        if not serve:
            continue
        n = int(p.get("tentativi") or 0) + 1
        tot = len((r["cadenze"].get(b["sez"]) or {}).get("intervalli", [])) + 1
        b["tag"] = [f"{n}° contatto di {tot}"] + b["tag"]
        b["tentativo"] = n
        ritardo = (oggi - date.fromisoformat(p["prossimo"])).days if p.get("prossimo") else 0
        if ritardo > 0:
            b["tag"].append(f"In ritardo di {ritardo} gg")
            b["_ritardo"] = ritardo
        if p.get("nota"):
            b["contesto"] += f" Ultima nota: {p['nota']}"
        b["_percorso"] = p
        tenute.append(b)
    return tenute


def bozze_richiami(percorsi_attivi: list[dict], oggi: date) -> list[dict]:
    out = []
    for p in K.richiami_di_oggi(percorsi_attivi, oggi):
        fissato = date.fromisoformat(p["prossimo"])
        tag = [f"Richiamo fissato per {GIORNI_IT[fissato.weekday()]} {fmt_gm(fissato)}"]
        if fissato < oggi:
            tag.append(f"In ritardo di {(oggi - fissato).days} gg")
        out.append(_bozza("richiamo", p.get("nome") or "", email=p.get("email") or "", pid=p.get("pid"),
                          tel=p.get("tel") or "", origine=p["sez"], tag=tag,
                          contesto=f"Richiamo chiesto in calendario ({p['sez']}). Ultima nota: {p.get('nota') or '—'}",
                          msg=M.richiamo(p.get("nome") or "", p.get("nota")), _percorso=p,
                          _motivo=f"richiamo concordato. Nota precedente: {p.get('nota') or 'nessuna'}"))
    return out


def arricchisci(page: Page, b: dict, sessioni_sett: list[dict]) -> dict:
    """Legge lo storico completo della persona e fa personalizzare riassunto e messaggio."""
    if not (b.get("email") or b.get("pid")):
        return b  # senza identità certa non apriamo schede (omonimi)
    try:
        b["pid"] = S.apri_scheda(page, pid=b.get("pid"), email=b.get("email") or None)
        sch = S.leggi_scheda(page)
        b["tel"] = b.get("tel") or sch["tel"]
        pagamenti = S.pagamenti_persona(page)
        orari = S.orari_persona(page)
    except Exception as e:  # noqa: BLE001 — una scheda illeggibile non deve fermare il giro
        b["tag"].append("Storico non letto")
        print(f"  storico non letto per {b['nome']}: {e}")
        return b
    prof = P.costruisci(sch, pagamenti, orari, sessioni_sett, cfg()["club"])
    r = ai.personalizza(b["sez"], b["nome"], b.get("_motivo", ""), b["msg"], prof, sch["timeline"], b["contesto"])
    b["contesto"], b["msg"], b["fonte_msg"] = r["contesto"], r["msg"], r["fonte"]
    b["tag"] += [t for t in r["tag"] if t not in b["tag"]]
    if r["msg"] == "":
        b["tag"].append("Non contattare? Leggi il riassunto")
    return b
