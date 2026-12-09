"""Lettura dello storico di una persona: dai dati grezzi della scheda MyH4C a fatti utili per il messaggio.

Regole semplici e verificabili (niente AI qui). Il risultato va nel riassunto per Chiara e nel prompt di
`ai.py`, che lo usa per scrivere il messaggio. Esempi: chi compra sempre sessioni singole → carnet da 10
con il risparmio calcolato; chi decide insieme agli amici → chiedere cosa ha deciso il gruppo.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import date

# parole nei commenti → segnale per il messaggio
TEMI = {
    "gruppo": (r"amic[ahio]|insieme|gruppo|collega|compagn[ao]|sorella|fratello|cugin[ao]",
               "Decide insieme ad altre persone: chiedere cosa hanno deciso e proporre di venire insieme."),
    "partner": (r"marito|moglie|fidanzat[ao]|compagn[ao] di vita|ragazz[ao]\b",
                "Ne parla con il partner: proporre una sessione da fare in coppia o chiedere com'è andata."),
    "prezzo": (r"prezz|cost[ao]|car[oa]\b|soldi|budget|economic|sconto",
               "Ha sollevato il tema del prezzo: partire dal costo a sessione, non dal totale."),
    "orari": (r"orari|turni|lavoro|tempo|impegn|tardi|presto",
              "Ha problemi di orari: proporre fasce precise in cui ci sono posti."),
    "salute": (r"infortun|dolore|male a|schiena|ginocchi|spalla|incint|gravidanz|operazion|medic",
               "Ha citato un problema fisico: chiedere come sta prima di proporre qualcosa."),
    "vacanza": (r"vacanz|ferie|viaggio|fuori città|trasfer",
                "Era via o lo sarà: chiedere quando rientra e fissare la data."),
}

FASCE = [(0, 12, "mattina"), (12, 15, "pausa pranzo"), (15, 18, "pomeriggio"), (18, 24, "sera")]
_ORA = re.compile(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)\b")
_EURO = re.compile(r"(\d+(?:[.,]\d{1,2})?)\s*€|€\s*(\d+(?:[.,]\d{1,2})?)")
_SINGOLA = re.compile(r"\b1\s*(sessione|session|sesión|clase|lezione|ingresso)\b|\bsingol", re.I)
_CARNET = re.compile(r"\b(5|10|20)\s*(sessioni|sessions|sesiones|clases|lezioni|ingressi)\b", re.I)


def fascia(ora: str) -> str | None:
    m = _ORA.search(ora or "")
    if not m:
        return None
    h = int(m.group(1))
    return next(n for a, b, n in FASCE if a <= h < b)


def importo(testo: str) -> float | None:
    m = _EURO.search(testo or "")
    if not m:
        return None
    return float((m.group(1) or m.group(2)).replace(",", "."))


def analizza_acquisti(pagamenti: list[dict], listino: dict) -> dict:
    """pagamenti: [{data, descrizione, importo, stato}] dalla scheda "Dati di pagamento" (solo quelli OK)."""
    ok = [p for p in pagamenti if not p.get("stato") or str(p.get("stato")).upper().startswith("OK")]
    prezzo_singola = float(listino.get(1) or listino.get("1") or 0) or None
    singole = []
    carnet = []
    for p in ok:
        desc = p.get("descrizione") or ""
        imp = p.get("importo") if isinstance(p.get("importo"), (int, float)) else importo(str(p.get("importo") or ""))
        if _SINGOLA.search(desc) or (prezzo_singola and imp == prezzo_singola and not _CARNET.search(desc)):
            singole.append(p)
        elif m := _CARNET.search(desc):
            carnet.append(int(m.group(1)))
    out = {"singole": len(singole), "carnet": carnet, "acquisti": len(ok)}
    p10 = float(listino.get(10) or listino.get("10") or 0)
    if prezzo_singola and p10:
        out["risparmio_carnet10"] = round(prezzo_singola * 10 - p10)
        out["prezzo_lezione_carnet10"] = round(p10 / 10, 2)
        out["prezzo_singola"] = prezzo_singola
        out["prezzo_carnet10"] = p10
    return out


def fascia_preferita(orari: list[str]) -> tuple[str | None, float]:
    """Dagli orari delle sessioni prenotate/fatte: fascia più frequente e quota sul totale."""
    f = [x for x in (fascia(o) for o in orari) if x]
    if not f:
        return None, 0.0
    nome, n = Counter(f).most_common(1)[0]
    return nome, n / len(f)


def posti_liberi_fascia(sessioni_sett: list[dict], fascia_nome: str, capienza: int | None) -> dict | None:
    """sessioni_sett: [{giorno, ora, prenotati}] delle prossime lezioni. Serve la capienza da config."""
    if not capienza:
        return None
    liberi = [capienza - s["prenotati"] for s in sessioni_sett
              if s.get("prenotati") is not None and fascia(s.get("ora", "")) == fascia_nome]
    liberi = [x for x in liberi if x >= 0]
    if not liberi:
        return None
    return {"min": min(liberi), "max": max(liberi), "media": round(sum(liberi) / len(liberi), 1), "lezioni": len(liberi)}


def temi(testo_storico: str) -> list[str]:
    t = (testo_storico or "").lower()
    return [k for k, (rx, _) in TEMI.items() if re.search(rx, t)]


def costruisci(scheda: dict, pagamenti: list[dict] | None, orari: list[str] | None,
               sessioni_sett: list[dict] | None, cfg_club: dict) -> dict:
    """Profilo della persona: fatti (dati) + segnali (frasi pronte per Chiara e per il prompt)."""
    storico = scheda.get("timeline") or ""
    acq = analizza_acquisti(pagamenti or [], cfg_club.get("listino_carnet", {}))
    fascia_nome, quota = fascia_preferita(orari or [])
    posti = posti_liberi_fascia(sessioni_sett or [], fascia_nome, cfg_club.get("posti_per_lezione")) if fascia_nome else None
    trovati = temi(storico)

    segnali: list[str] = []
    if acq["singole"] >= 3 and not any(c >= 10 for c in acq["carnet"]):
        s = f"Compra sempre sessioni singole ({acq['singole']} acquisti)"
        if "risparmio_carnet10" in acq:
            s += (f": con il carnet da 10 ({acq['prezzo_carnet10']:.0f} €) paga {acq['prezzo_lezione_carnet10']:.2f} € "
                  f"a lezione invece di {acq['prezzo_singola']:.0f} €, risparmio {acq['risparmio_carnet10']} € ogni 10 lezioni.")
        segnali.append(s)
    if fascia_nome and quota >= 0.6:
        s = f"Si allena quasi sempre di {fascia_nome}"
        if posti:
            s += (f"; in quella fascia le prossime lezioni hanno {posti['min']}-{posti['max']} posti liberi "
                  "(si prenota anche all'ultimo)")
        segnali.append(s + ".")
    segnali += [TEMI[k][1] for k in trovati]

    return {
        "fatti": {"acquisti": acq, "fascia": fascia_nome, "quota_fascia": round(quota, 2), "posti": posti,
                  "temi": trovati, "ultimo_allenamento": scheda.get("ultimo_txt"),
                  "totale_allenamenti": scheda.get("totale")},
        "segnali": segnali,
        "ha_storico": bool(acq["acquisti"]) or len(storico.strip()) > 80,
    }
