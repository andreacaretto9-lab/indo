"""Scrittura di un commento sulla scheda di un fitboxer. È l'UNICA scrittura che Boost fa su MyH4C.

Flusso verificato a mano il 9/12/2026 (vedi docs/myh4c-mappa.md → "Aggiungere un commento").
"""
from __future__ import annotations

import re
import time

from playwright.sync_api import Page

from .scrape import apri_scheda


class CommentoNonSalvato(Exception):
    pass


def scrivi_commento(page: Page, titolo: str, testo: str, pid: str | None = None, email: str | None = None) -> str:
    """Ritorna l'id profilo su cui ha scritto. Solleva CommentoNonSalvato se non trova la conferma."""
    if not pid and not email:
        raise ValueError("Serve pid o email: mai scrivere cercando solo per nome")
    pid = apri_scheda(page, pid=pid, email=email)

    page.locator("button", has_text="more_horiz").last.click()       # pulsante flottante
    time.sleep(0.6)
    page.locator("a", has_text="comment").first.click()               # prima voce del menu
    dialog = page.locator(".q-dialog", has_text="Aggiungi un commento")
    dialog.wait_for(timeout=5000)
    dialog.get_by_placeholder("Titolo").fill(titolo)
    dialog.get_by_placeholder("Scrivi un commento...").fill(testo)
    dialog.get_by_role("button", name=re.compile("Salva", re.I)).click()

    # conferma: toast in spagnolo + commento in cima alla Timeline
    try:
        page.get_by_text(re.compile("comentario se ha añadido", re.I)).wait_for(timeout=6000)
    except Exception as e:  # noqa: BLE001
        raise CommentoNonSalvato("nessun toast di conferma") from e
    time.sleep(1)
    timeline = page.inner_text("main").split("Timeline", 1)[-1][:1500]
    if titolo not in timeline:
        raise CommentoNonSalvato("commento non visibile in Timeline")
    return pid
