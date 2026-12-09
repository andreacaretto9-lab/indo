"""Date di MyH4C: senza anno, in italiano, o relative in spagnolo ("hace 8 días")."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

MESI = {"gen": 1, "feb": 2, "mar": 3, "apr": 4, "mag": 5, "giu": 6, "lug": 7, "ago": 8, "set": 9, "ott": 10, "nov": 11, "dic": 12}


def parse_short(s: str, today: date | None = None) -> date | None:
    """'Mar 8 Dic, 17:30' -> date. Se la data risulterebbe futura è dell'anno prima."""
    today = today or date.today()
    m = re.search(r"(\d{1,2})\s+([A-Za-zà]{3})", s or "")
    if not m:
        return None
    mese = MESI.get(m.group(2).lower()[:3])
    if not mese:
        return None
    d = date(today.year, mese, int(m.group(1)))
    if d > today:
        d = date(today.year - 1, mese, int(m.group(1)))
    return d


def days_ago_relative(s: str) -> int | None:
    """'hace 8 días' / 'ayer' / 'hace 10 horas' / 'hace 2 meses' -> giorni (approssimati per mesi/anni)."""
    s = (s or "").lower().strip()
    if not s or s == "-":
        return None
    if "ayer" in s:
        return 1
    if "hora" in s or "minuto" in s or "segundo" in s:
        return 0
    m = re.search(r"(\d+|un|una)\s+(día|dias|días|semana|semanas|mes|meses|año|años)", s)
    if not m:
        return None
    n = 1 if m.group(1) in ("un", "una") else int(m.group(1))
    unit = m.group(2)
    if unit.startswith("d"):
        return n
    if unit.startswith("sem"):
        return n * 7
    if unit.startswith("mes"):
        return n * 30
    return n * 365


def fmt_gm(d: date) -> str:
    return f"{d.day}/{d.month}"


def stamp() -> str:
    return datetime.now().strftime("%d/%m %H:%M")
