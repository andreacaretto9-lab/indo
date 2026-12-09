"""Riconosce nel commento di Chiara quando richiamare una persona ("la richiamo giovedì", "tra una settimana").

La stessa logica esiste in JavaScript dentro web/index.html (funzione `trovaRichiamo`), così la pagina
mostra subito la data proposta. I casi di prova comuni sono in tests/casi_richiami.json e valgono per entrambe.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
_GIORNI_RE = {g: g.replace("ì", "[iì']?") for g in GIORNI}
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre",
        "ottobre", "novembre", "dicembre"]
NUMERI = {"un": 1, "uno": 1, "una": 1, "due": 2, "tre": 3, "quattro": 4, "cinque": 5, "sei": 6, "sette": 7,
          "otto": 8, "nove": 9, "dieci": 10, "quindici": 15}

# senza una di queste parole una data nel commento non è un richiamo ("è venuta giovedì")
INTENTO = re.compile(
    r"richiam|ricontatt|risent|riscriv|ricontrol|chiam|scriv|sentir|contatt|aggiorn|ripass|passa|"
    r"fa(rà|r[aà])? sapere|far[aà] sapere|decid|pens|torna|risponde|ricordar|da sentire|follow",
    re.I,
)


def trova_richiamo(testo: str, oggi: date) -> date | None:
    """Data di richiamo citata nel testo, o None. Solo date future (da domani in poi)."""
    t = (testo or "").lower()
    if not t.strip() or not INTENTO.search(t):
        return None

    if re.search(r"\bdopodomani\b", t):
        return oggi + timedelta(days=2)
    if re.search(r"\bdomani\b", t):
        return oggi + timedelta(days=1)

    m = re.search(r"\b(?:tra|fra)\s+(\d+|" + "|".join(NUMERI) + r")\s+(giorn[oi]|settiman[ae]|mes[ei])\b", t)
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else NUMERI[m.group(1)]
        unita = m.group(2)
        giorni = n if unita.startswith("giorn") else n * 7 if unita.startswith("settiman") else n * 30
        return oggi + timedelta(days=giorni)

    # "il 15/12", "15-12", "15/12/2026"
    m = re.search(r"\b(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{2,4}))?\b", t)
    if m:
        d = _data_valida(int(m.group(1)), int(m.group(2)), m.group(3), oggi)
        if d:
            return d

    # "15 dicembre"
    m = re.search(r"\b(\d{1,2})\s+(" + "|".join(MESI) + r")\b", t)
    if m:
        d = _data_valida(int(m.group(1)), MESI.index(m.group(2)) + 1, None, oggi)
        if d:
            return d

    if re.search(r"\bfine mese\b", t):
        primo_prossimo = (oggi.replace(day=28) + timedelta(days=4)).replace(day=1)
        ultimo = primo_prossimo - timedelta(days=1)
        return ultimo if ultimo > oggi else None

    for i, g in enumerate(GIORNI):
        m = re.search(r"\b" + _GIORNI_RE[g] + r"(\s+prossimo|\s+della\s+prossima\s+settimana)?\b", t)
        if m:
            avanti = (i - oggi.weekday()) % 7 or 7  # oggi è giovedì e scrive "giovedì" → giovedì prossimo
            if m.group(1) and avanti < 7 and "settimana" in m.group(1):
                avanti += 7
            return oggi + timedelta(days=avanti)

    if re.search(r"settimana prossima|prossima settimana", t):
        return oggi + timedelta(days=7 - oggi.weekday())  # lunedì prossimo
    return None


def _data_valida(giorno: int, mese: int, anno: str | None, oggi: date) -> date | None:
    try:
        if anno:
            a = int(anno)
            a = a + 2000 if a < 100 else a
            d = date(a, mese, giorno)
        else:
            d = date(oggi.year, mese, giorno)
            if d <= oggi:
                d = date(oggi.year + 1, mese, giorno)
    except ValueError:
        return None
    return d if d > oggi else None
