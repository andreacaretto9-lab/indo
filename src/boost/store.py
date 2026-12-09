"""Salvataggio su Supabase (REST, service key). Non sovrascrive mai il lavoro di Chiara."""
from __future__ import annotations

import os
from urllib.parse import quote

import requests

from .config import cfg

# campi che scrive Chiara dalla pagina: un nuovo giro non li tocca mai
LAVORO = ("fatto", "fatto_alle", "esito", "esito_alle", "commento", "commento_alle", "richiamo", "msg",
          "sync", "sync_errore", "sync_n")


def _h(extra: dict | None = None):
    key = os.environ[cfg()["supabase"]["service_key_env"]]
    h = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    return {**h, **(extra or {})}


def _url(path: str) -> str:
    return cfg()["supabase"]["url"].rstrip("/") + "/rest/v1/" + path


def _in(valori) -> str:
    return "(" + ",".join('"' + str(v).replace('"', '\\"') + '"' for v in valori) + ")"


def _get(path: str) -> list[dict]:
    r = requests.get(_url(path), headers=_h(), timeout=30)
    r.raise_for_status()
    return r.json()


def _patch(path: str, dati: dict) -> None:
    requests.patch(_url(path), headers=_h(), json=dati, timeout=30).raise_for_status()


def _upsert(tabella: str, righe: list[dict]) -> None:
    if righe:
        requests.post(_url(tabella), headers=_h({"Prefer": "resolution=merge-duplicates"}), json=righe,
                      timeout=30).raise_for_status()


# ---------------------------------------------------------------- tasks
def upsert_tasks(tasks: list[dict]) -> None:
    """Inserisce le task nuove; per quelle esistenti aggiorna solo i campi generati (contesto, tag…)."""
    tasks = [{k: v for k, v in t.items() if not k.startswith("_")} for t in tasks]
    if not tasks:
        return
    esistenti = {r["id"] for r in _get(f"tasks?select=id&id=in.{quote(_in(t['id'] for t in tasks))}")}
    nuove = [t for t in tasks if t["id"] not in esistenti]
    if nuove:
        requests.post(_url("tasks"), headers=_h(), json=nuove, timeout=30).raise_for_status()
    for t in tasks:
        if t["id"] in esistenti:
            dati = {k: v for k, v in t.items() if k not in LAVORO and k != "id"}
            _patch(f"tasks?id=eq.{quote(t['id'])}", dati)


def task_del_giorno(giorno: str) -> list[dict]:
    return _get(f"tasks?select=*&giorno=eq.{giorno}")


def task_lavorate_non_sincronizzate() -> list[dict]:
    """Candidate alla sync serale: il filtro fine lo fa sync.da_sincronizzare."""
    return _get("tasks?select=*&sync=is.null&or=(fatto.is.true,esito.neq.,commento.neq.,richiamo.not.is.null)"
                "&order=giorno.asc")


def segna(id_: str, **campi) -> None:
    _patch(f"tasks?id=eq.{quote(id_)}", campi)


def ultime_task_persona(email: str, limite: int = 5) -> list[dict]:
    return _get(f"tasks?select=giorno,sez,esito,commento,msg,fatto&email=eq.{quote(email)}"
                f"&order=giorno.desc&limit={limite}")


def task_per_telefono(cifre_finali: str) -> list[dict]:
    """Task recenti di una persona dato il telefono (ultime 9 cifre, per ignorare prefissi e spazi)."""
    return _get(f"tasks?select=*&tel=like.*{quote(cifre_finali)}&order=giorno.desc&limit=5")


# ---------------------------------------------------------------- percorsi
def percorsi(ids: list[str] | None = None) -> list[dict]:
    if ids is None:
        return _get("percorsi?select=*&stato=eq.attivo")
    if not ids:
        return []
    out = []
    for i in range(0, len(ids), 80):  # URL non troppo lunghe
        out += _get(f"percorsi?select=*&id=in.{quote(_in(ids[i:i + 80]))}")
    return out


def salva_percorsi(righe: list[dict]) -> None:
    _upsert("percorsi", righe)


# ---------------------------------------------------------------- agente WhatsApp
def wa_messaggi_del_giorno(giorno: str) -> list[dict]:
    return _get(f"wa_messaggi?select=*&giorno=eq.{giorno}&order=ricevuto_il.asc")


def salva_commento_agente(riga: dict) -> None:
    _upsert("commenti_agente", [riga])


def commenti_agente_da_sincronizzare() -> list[dict]:
    return _get("commenti_agente?select=*&stato=eq.approvato&sync=is.null")


def segna_commento_agente(id_: str, **campi) -> None:
    _patch(f"commenti_agente?id=eq.{quote(id_)}", campi)
