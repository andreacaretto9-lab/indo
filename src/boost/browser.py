"""Apertura del browser con profilo persistente (login MyH4C fatto una volta a mano)."""
from __future__ import annotations

import contextlib
import time
from typing import Iterator

from playwright.sync_api import BrowserContext, Page, sync_playwright

from .config import cfg


@contextlib.contextmanager
def open_myh4c(headless: bool | None = None) -> Iterator[Page]:
    c = cfg()["myh4c"]
    with sync_playwright() as p:
        ctx: BrowserContext = p.chromium.launch_persistent_context(
            user_data_dir=c["user_data_dir"],
            headless=c.get("headless", False) if headless is None else headless,
            timezone_id=c.get("timezone", "Europe/Rome"),  # MyH4C mostra le date nel fuso del browser
            locale="it-IT",
            viewport={"width": 1470, "height": 900},
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            yield page
        finally:
            ctx.close()


def goto(page: Page, route: str, wait_text: str | None = None, timeout: float = 15) -> None:
    """route senza base, es. 'dashboard/engagement' o 'fitboxers/<id>'."""
    page.goto(cfg()["myh4c"]["base_url"] + route)
    if wait_text:
        page.get_by_text(wait_text).first.wait_for(timeout=timeout * 1000)
    else:
        page.wait_for_load_state("networkidle")


def is_logged_in(page: Page) -> bool:
    goto(page, "dashboard")
    time.sleep(2)
    return "BRESCIA" in page.inner_text("body").upper()


def scroll_collect(page: Page, container: str, row_key, max_rounds: int = 120, step: int = 300) -> dict:
    """Tabelle con virtual scroll (Engagement, Ordini): scorre il contenitore e accumula le righe.

    row_key(cells) -> chiave univoca (email, id transazione) o None per saltare.
    Ritorna {chiave: [testo celle]}.
    """
    rows: dict = {}
    page.eval_on_selector(container, "el => el.scrollTop = 0")
    stable = 0
    for _ in range(max_rounds):
        cells_list = page.eval_on_selector_all(
            "tbody tr",
            "trs => trs.map(r => [...r.querySelectorAll('td')].map(c => c.innerText.replace(/\\s+/g,' ').trim()))",
        )
        before = len(rows)
        for cells in cells_list:
            if len(cells) < 4:
                continue
            k = row_key(cells)
            if k:
                rows[k] = cells
        stable = stable + 1 if len(rows) == before else 0
        at_end = page.eval_on_selector(
            container, f"el => {{ const e = el.scrollTop + el.clientHeight >= el.scrollHeight - 2; el.scrollTop += {step}; return e; }}"
        )
        time.sleep(0.25)
        if at_end and stable >= 3:
            break
    return rows
