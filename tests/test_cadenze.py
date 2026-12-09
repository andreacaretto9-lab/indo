from datetime import date, timedelta

import yaml

from boost import cadenze as K
from conftest import ROOT

REGOLE = yaml.safe_load((ROOT / "config.example.yaml").read_text(encoding="utf-8"))["regole"]
D0 = date(2026, 12, 9)


def task(p, giorno, **kw):
    return {"giorno": giorno.isoformat(), "sez": p["sez"], **kw}


def test_primo_contatto_crea_percorso():
    p, serve = K.decidi(None, "followup", D0, REGOLE, email="a@x.it", nome="Anna Rossi")
    assert serve and p["tentativi"] == 0 and p["prossimo"] == D0.isoformat()


def test_sequenza_followup_poi_parcheggio():
    # followup: intervalli [1, 2, 4] → contatti a giorno 0, 1, 3, 7 poi parcheggiato
    p, _ = K.decidi(None, "followup", D0, REGOLE, email="a@x.it")
    giorni = []
    g = D0
    for _ in range(4):
        giorni.append((g - D0).days)
        p = K.aggiorna_dopo_task(p, task(p, g, fatto=True, esito="Non risponde"), REGOLE)
        if p["stato"] != "attivo":
            break
        g = date.fromisoformat(p["prossimo"])
        assert K.decidi(p, "followup", g - timedelta(days=1), REGOLE)[1] is False  # non prima del dovuto
        assert K.decidi(p, "followup", g, REGOLE)[1] is True
    assert giorni == [0, 1, 3, 7]
    assert p["stato"] == "parcheggiato"
    assert K.decidi(p, "followup", g + timedelta(days=10), REGOLE)[1] is False


def test_parcheggiato_riparte_dopo_molto_tempo():
    p = {**K.nuovo_percorso("inattivo", D0, email="a@x.it"), "stato": "parcheggiato", "ultimo_contatto": D0.isoformat()}
    assert K.decidi(p, "inattivo", D0 + timedelta(days=30), REGOLE)[1] is False
    nuovo, serve = K.decidi(p, "inattivo", D0 + timedelta(days=45), REGOLE, email="a@x.it")
    assert serve and nuovo["tentativi"] == 0


def test_task_non_fatta_resta_in_ritardo():
    p, _ = K.decidi(None, "client", D0, REGOLE, email="a@x.it")
    p2 = K.aggiorna_dopo_task(p, task(p, D0, fatto=False), REGOLE)
    assert p2 == p
    assert K.decidi(p2, "client", D0 + timedelta(days=1), REGOLE)[1] is True


def test_iscritto_chiude():
    p, _ = K.decidi(None, "followup", D0, REGOLE, email="a@x.it")
    p = K.aggiorna_dopo_task(p, task(p, D0, fatto=True, esito="Iscritto / sistemato"), REGOLE)
    assert p["stato"] == "chiuso" and p["motivo"] == "successo"


def test_richiamo_dal_calendario_vince_sulla_cadenza():
    p, _ = K.decidi(None, "followup", D0, REGOLE, email="a@x.it")
    gio = date(2026, 12, 17)
    p = K.aggiorna_dopo_task(p, task(p, D0, fatto=True, esito="Risposto", richiamo=gio.isoformat(),
                                     commento="ne parla con le amiche, la richiamo giovedì 17"), REGOLE)
    assert p["forzato"] and p["prossimo"] == gio.isoformat()
    # la cadenza normale non la tira fuori prima...
    assert K.decidi(p, "followup", D0 + timedelta(days=1), REGOLE)[1] is False
    # ...ma il richiamo sì, quel giorno
    assert K.richiami_di_oggi([p], gio) == [p]
    assert K.richiami_di_oggi([p], gio - timedelta(days=1)) == []


def test_richiamare_senza_data_usa_default():
    p, _ = K.decidi(None, "carrello", D0, REGOLE, nome="Mario Bianchi")
    p = K.aggiorna_dopo_task(p, task(p, D0, fatto=True, esito="Richiamare"), REGOLE)
    assert p["prossimo"] == (D0 + timedelta(days=REGOLE["richiamo_default_giorni"])).isoformat()


def test_rilettura_idempotente():
    p, _ = K.decidi(None, "followup", D0, REGOLE, email="a@x.it")
    t0 = task(p, D0, fatto=True)
    p1 = K.aggiorna_dopo_task(p, t0, REGOLE)
    assert K.aggiorna_dopo_task(p1, t0, REGOLE)["tentativi"] == 1  # stessa task riletta
    g1 = date.fromisoformat(p1["prossimo"])
    p2 = K.aggiorna_dopo_task(p1, task(p1, g1, fatto=True), REGOLE)
    assert K.aggiorna_dopo_task(p2, t0, REGOLE) == p2  # task vecchia riletta: nessun effetto


def test_tetto_rimanda_le_meno_urgenti_ma_non_prove_e_richiami():
    tasks = ([{"sez": "prova"}] * 3 + [{"sez": "richiamo"}] * 2 + [{"sez": "inattivo", "tentativo": 1}] * 5
             + [{"sez": "pagamento", "tentativo": 1}] * 3 + [{"sez": "followup", "tentativo": 2, "_ritardo": 2}])
    oggi, rimandate = K.pianifica(tasks, D0, 8, REGOLE)
    assert [t["sez"] for t in oggi] == ["prova"] * 3 + ["richiamo"] * 2 + ["pagamento"] * 3
    assert len(rimandate) == 6 and all(t["sez"] in ("followup", "inattivo") for t in rimandate)
    oggi, _ = K.pianifica(tasks, D0, 2, REGOLE)
    assert len(oggi) == 5  # prove e richiami anche oltre il tetto
