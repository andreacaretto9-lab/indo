"""Lettura di MyH4C. Solo lettura: nessuna funzione qui clicca pulsanti che modificano dati.

Ogni funzione ritorna dati semplici (dict/list). Selettori e stranezze: docs/myh4c-mappa.md.
DA VERIFICARE con il browser visibile prima dell'uso in automatico.
"""
from __future__ import annotations

import re
import time
from datetime import date, timedelta

from playwright.sync_api import Page

from .browser import goto, scroll_collect
from .dates import days_ago_relative, parse_short

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def _email(text: str) -> str:
    m = EMAIL_RE.search(text or "")
    return m.group(0).lower() if m else ""


# ---------------------------------------------------------------- Engagement
def engagement(page: Page) -> list[dict]:
    """Tutti i soci della tabella Engagement: nome, email, tel, mesi, ultima sessione, stato."""
    goto(page, "dashboard/engagement", wait_text="Fitboxers List")
    time.sleep(2)
    rows = scroll_collect(page, ".q-table__middle.q-virtual-scroll", lambda c: _email(c[1]))
    out = []
    for email, c in rows.items():
        nome = EMAIL_RE.sub("", c[1]).strip()
        ultima = parse_short(c[4])
        out.append({
            "nome": nome, "email": email, "tel": c[2], "mesi": int(c[3]) if c[3].isdigit() else None,
            "ultima_txt": c[4], "ultima": ultima.isoformat() if ultima else None,
            "giorni": (date.today() - ultima).days if ultima else None, "stato": c[6] if len(c) > 6 else "",
        })
    return out


def engagement_detail(page: Page, email: str) -> dict:
    """Pannello 'Fitboxer Detail' di una riga: abbonamento, prossima prenotazione, n. prenotazioni.
    Presuppone di essere già su Engagement."""
    container = ".q-table__middle.q-virtual-scroll"
    page.eval_on_selector(container, "el => el.scrollTop = 0")
    for _ in range(80):
        row = page.locator("tbody tr", has_text=email)
        if row.count():
            row.first.scroll_into_view_if_needed()
            row.first.locator("td").nth(1).click()
            break
        page.eval_on_selector(container, "el => el.scrollTop += 250")
        time.sleep(0.15)
    else:
        return {"trovato": False}
    panel = page.locator(".q-card", has_text=email).filter(has_text="Bookings")
    panel.first.wait_for(timeout=5000)
    t = re.sub(r"\s+", " ", panel.first.inner_text())
    return {
        "trovato": True,
        "abbonamento": (re.search(r"Subscription (.*?) (Next Booking|Bookings)", t) or [None, ""])[1],
        "prossima": (re.search(r"Next Booking (.*?) Bookings", t) or [None, ""])[1],
        "prenotazioni": int((re.search(r"Bookings (\d+)", t) or [None, "0"])[1]),
    }


# ---------------------------------------------------------------- Sessioni
GIORNI_SETT = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"]
_INTESTAZIONE_GIORNO = re.compile(r"^\s*(\d{1,2})\s+(" + "|".join(GIORNI_SETT) + r")", re.I)


def _orari_per_giorno(page: Page) -> dict[int, list[dict]]:
    """Pagina #/sessions: {numero del giorno: [{ora, testo card}]}. Le card stanno sotto l'intestazione
    del loro giorno (es. "9 Mercoledì"); usiamo la posizione verticale per assegnarle.
    TODO verificare con il browser visibile: struttura delle intestazioni e dei badge."""
    elementi = page.eval_on_selector_all(
        "body *",
        r"""els => els.filter(e => e.children.length === 0 || e.classList.contains('q-card')).map(e => ({
              testo: (e.innerText || '').replace(/\s+/g, ' ').trim(),
              card: e.classList.contains('q-card'),
              top: e.getBoundingClientRect().top + window.scrollY }))""",
    )
    intestazioni = sorted((e["top"], int(m.group(1))) for e in elementi if not e["card"]
                          and (m := _INTESTAZIONE_GIORNO.match(e["testo"])) and len(e["testo"]) < 25)
    out: dict[int, list[dict]] = {}
    for e in elementi:
        if not e["card"]:
            continue
        m = re.search(r"\b(\d\d:\d\d)\b", e["testo"])
        if not m:
            continue
        giorno = None
        for top, n in intestazioni:
            if top <= e["top"]:
                giorno = n
        if giorno is not None:
            out.setdefault(giorno, []).append({"ora": m.group(1), "testo": e["testo"]})
    return out


def sessioni_settimana(page: Page) -> list[dict]:
    """Prossime lezioni con il numero di prenotati (somma dei badge della card), per stimare i posti liberi.
    TODO verificare: i badge sono numeri nella card (grigio, giallo, nero, viola = aggregatori)."""
    goto(page, "sessions", wait_text="Prossime sessioni")
    time.sleep(2)
    out = []
    for giorno, cards in _orari_per_giorno(page).items():
        for c in cards:
            numeri = [int(x) for x in re.findall(r"\b(\d{1,2})\b", c["testo"].replace(c["ora"], ""))]
            out.append({"giorno": giorno, "ora": c["ora"], "prenotati": sum(numeri) if numeri else None})
    return out


def sessioni_giorno(page: Page, giorno: date) -> list[dict]:
    """Lezioni di un giorno con i partecipanti. Le card vanno aperte con un click vero sull'orario.
    NB: le lezioni dello stesso orario in giorni diversi hanno lo stesso testo: si clicca la card
    sotto l'intestazione giusta."""
    goto(page, "sessions", wait_text="Prossime sessioni")
    time.sleep(2)
    orari = [c["ora"] for c in _orari_per_giorno(page).get(giorno.day, [])]
    out = []
    for t in orari:
        goto(page, "sessions", wait_text="Prossime sessioni")
        time.sleep(1.5)
        intest = page.locator("text=" + f"/^\\s*{giorno.day}\\s+({'|'.join(GIORNI_SETT)})/i").first
        y0 = intest.bounding_box()["y"] if intest.count() else 0
        candidati = page.get_by_text(t, exact=True)
        cliccato = False
        for i in range(candidati.count()):
            box = candidati.nth(i).bounding_box()
            if box and box["y"] >= y0:
                candidati.nth(i).click()
                cliccato = True
                break
        if not cliccato:
            continue
        page.wait_for_url(re.compile(r"#/sessions/"), timeout=8000)
        time.sleep(2)
        sid = page.url.rsplit("/", 1)[-1]
        cards = page.eval_on_selector_all(
            ".q-card", "cs => cs.map(c => c.innerText.replace(/\\s+/g,' ').trim()).filter(t => t.includes('@'))"
        )
        partecipanti = []
        for txt in cards:
            em = _email(txt)
            # testo tipo "Mario Rossi 1mario.rossi@example.com X": la sigla è il carattere prima dell'email
            m = re.search(r"^(.*?)\s+([A-Z1])\s*" + re.escape(em.split("@")[0][:3]), txt, re.I)
            nome = m.group(1) if m else EMAIL_RE.sub("", txt).strip(" X")
            sigla = m.group(2).upper() if m else "?"
            if sigla == "1":
                sigla = "F"  # badge giallo "1" = First Booking (da verificare)
            partecipanti.append({"nome": re.sub(r"^\d+\s+", "", nome).strip(), "email": em, "sigla": sigla})
        out.append({"ora": t, "id": sid, "partecipanti": partecipanti})
    return out


def sessioni_oggi(page: Page) -> list[dict]:
    return sessioni_giorno(page, date.today())


# ---------------------------------------------------------------- Liste Summary
def lista_summary(page: Page, tipo: str, da: date, a: date) -> list[dict]:
    """tipo = 'wo_no' (web offer non prenotate) o 'deb_no' (debuttanti senza acquisto)."""
    goto(page, f"dashboard/fitboxers/{tipo}?from={da.isoformat()}&to={a.isoformat()}", wait_text="Fitboxers")
    time.sleep(2)
    txt = page.inner_text("main")
    # blocchi: "8 DICEMBRE, 00:51\n\nNome Cognome\nDemail insert_comment\n7 Dicembre 2026, 17:00: Trainer"
    out = []
    for m in re.finditer(r"(\d{1,2} [A-Z]+, \d\d:\d\d)\s+(.+?)\n([A-Z])([\w.+-]+@[\w.-]+)[^\n]*\n?([^\n]*)", txt):
        out.append({"evento": m.group(1), "nome": m.group(2).strip(), "sigla": m.group(3),
                    "email": m.group(4).lower(), "dettaglio": m.group(5).strip()})
    return out


# ---------------------------------------------------------------- Scheda
def apri_scheda(page: Page, pid: str | None = None, email: str | None = None) -> str | None:
    """Apre la scheda per id o, in mancanza, cercando l'email. Ritorna l'id."""
    if pid:
        goto(page, f"fitboxers/{pid}", wait_text="Timeline")
        return pid
    goto(page, "fitboxers", wait_text="Fitboxer")
    box = page.get_by_label("Cerca...")
    box.fill(email)
    page.get_by_role("button", name=re.compile("Cerca", re.I)).first.click()
    card = page.locator(".q-card", has_text=email)
    card.first.wait_for(timeout=8000)
    card.first.locator(".col.cursor-pointer").first.click()
    page.wait_for_url(re.compile(r"#/fitboxers/[0-9a-f]{24}"), timeout=8000)
    page.get_by_text("Timeline").first.wait_for(timeout=8000)
    return page.url.rsplit("/", 1)[-1]


def leggi_scheda(page: Page) -> dict:
    """Dati della scheda aperta: telefono, ultimo allenamento, totale, timeline grezza (con i commenti)."""
    time.sleep(0.8)
    t = page.inner_text("main")
    tel = (re.search(r"(\+?\d[\d ]{8,})", t) or [None, ""])[1].replace(" ", "")
    ultimo = (re.search(r"Ultimo allenamento\s+([^\n]+)", t) or [None, ""])[1]
    totale = (re.search(r"Totale allenamenti\s+(\d+)", t) or [None, None])[1]
    timeline = t.split("Timeline", 1)[1] if "Timeline" in t else ""
    return {"tel": tel, "ultimo_txt": ultimo, "ultimo_giorni": days_ago_relative(ultimo),
            "totale": int(totale) if totale else None, "timeline": timeline[:4000]}


def sessioni_residue(page: Page) -> int | None:
    """Contatore 'Sessioni N' nella scheda Prenotazioni (scheda già aperta). NON aprire la finestra."""
    page.get_by_role("tab", name=re.compile("Prenotazioni", re.I)).click()
    # ATTENZIONE (errore del 9/12): il contatore mostra prima "Sessioni 0" come valore provvisorio
    # e solo dopo il valore vero (misurato: 0 a ~0,4 s, 3 a ~0,8 s; sotto carico può volerci di più).
    # Un'attesa fissa non basta: leggiamo finché il valore resta uguale per 2 s di fila, minimo 3 s.
    letture: list[tuple[float, int | None]] = []
    inizio = time.time()
    while time.time() - inizio < 12:
        m = re.search(r"Sessioni\s*(\d+)", page.inner_text("main"))
        letture.append((time.time(), int(m.group(1)) if m else None))
        recenti = [v for t, v in letture if t >= letture[-1][0] - 2]
        if time.time() - inizio >= 3 and len(set(recenti)) == 1 and recenti[0] is not None:
            return recenti[0]
        time.sleep(0.4)
    return None  # valore non stabile: meglio nessun dato che un dato sbagliato


# ---------------------------------------------------------------- Client
def elenco_client(page: Page) -> list[dict]:
    """Fitboxer → Filtra → Per tipo: Client. Raccoglie nome/email/tel di tutte le pagine."""
    goto(page, "fitboxers", wait_text="Fitboxer")
    page.get_by_role("button", name=re.compile("Filtra", re.I)).click()
    page.get_by_text("Per tipo").click()          # toggle
    page.locator(".q-select").first.click()       # TODO verificare selettore del menu a tendina
    page.get_by_role("option", name="Client").click()
    page.get_by_role("button", name=re.compile(r"^\s*Cerca\s*$", re.I)).last.click()
    time.sleep(2)
    out: dict = {}
    while True:
        for txt in page.eval_on_selector_all(".q-card", "cs => cs.map(c => c.innerText.replace(/\\s+/g,' ').trim())"):
            em = _email(txt)
            if em:
                out[em] = {"email": em, "testo": txt, "speciale": txt.startswith("star")}
        nxt = page.get_by_role("button", name=re.compile("Successivo", re.I))
        info = page.inner_text("main")
        m = re.search(r"Pagina (\d+) di (\d+)", info)
        if not m or m.group(1) == m.group(2):
            break
        nxt.click()
        time.sleep(2.5)
    return list(out.values())


# ---------------------------------------------------------------- Ordini
def ordini(page: Page, tab: str = "Pagamenti") -> list[dict]:
    """tab = 'Pagamenti' o 'Carrello abbandonato'. Mese corrente (selettore in alto)."""
    goto(page, "orders", wait_text="Pagamenti")
    if tab != "Pagamenti":
        page.get_by_role("tab", name=re.compile(tab, re.I)).click()
    time.sleep(2.5)
    rows = scroll_collect(page, ".q-table__middle", lambda c: c[1] + "|" + c[3] + "|" + c[8], step=400)
    out = []
    for c in rows.values():
        out.append({
            "importo": c[1].replace("credit_card", "").strip(),
            "stato": re.sub(r"(clear|done|update|stop)$", "", c[2]).strip(" .").strip(),
            "quando": c[3], "descrizione": c[4], "fitboxer": c[8][1:].strip() if c[8] else "",
            "sigla": c[8][:1] if c[8] else "", "creato": c[10] if len(c) > 10 else "",
        })
    return out


# ---------------------------------------------------------------- Storico della persona (scheda già aperta)
def _righe_tabella(page: Page) -> list[list[str]]:
    return page.eval_on_selector_all(
        "main tbody tr",
        "trs => trs.map(r => [...r.querySelectorAll('td')].map(c => c.innerText.replace(/\\s+/g,' ').trim()))",
    )


def pagamenti_persona(page: Page) -> list[dict]:
    """Scheda "Dati di pagamento": [{data, descrizione, importo, stato, celle}].
    TODO verificare con il browser visibile: ordine delle colonne. Il parsing è tollerante: cerca
    l'importo (€), lo stato (OK / Non pagato / ...) e usa la cella più lunga come descrizione."""
    page.get_by_role("tab", name=re.compile("pagamento", re.I)).click()
    time.sleep(2)
    out = []
    for celle in _righe_tabella(page):
        if len(celle) < 2:
            continue
        testo = " | ".join(celle)
        imp = re.search(r"(\d+(?:[.,]\d{1,2})?)\s*€|€\s*(\d+(?:[.,]\d{1,2})?)", testo)
        stato = next((c for c in celle if re.fullmatch(r"(OK|Non pagato|In sospeso|Annullato)\b.*", c, re.I)), "")
        data = next((c for c in celle if re.search(r"\d{1,2}[/ -]\w+[/ -]\d{2,4}|\d{4}-\d\d-\d\d", c)), "")
        out.append({"data": data, "descrizione": max(celle, key=len), "stato": stato,
                    "importo": float((imp.group(1) or imp.group(2)).replace(",", ".")) if imp else None,
                    "celle": celle})
    return out


def orari_persona(page: Page) -> list[str]:
    """Scheda "Prenotazioni": orari (HH:MM) delle sessioni prenotate o fatte, per capire la fascia preferita.
    TODO verificare: colonne della tabella prenotazioni."""
    page.get_by_role("tab", name=re.compile("Prenotazioni", re.I)).click()
    time.sleep(2)
    orari = []
    for celle in _righe_tabella(page):
        m = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", " ".join(celle))
        if m:
            orari.append(m.group(0))
    return orari
