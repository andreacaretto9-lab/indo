from boost import ai

PROF = {"segnali": ["Compra sempre sessioni singole"], "fatti": {}, "ha_storico": True}


def test_ripiego_sul_template_se_claude_non_risponde(monkeypatch):
    monkeypatch.setattr(ai, "_chiama", lambda *a, **k: None)
    r = ai.personalizza("client", "Anna Rossi", "rinnovo", "MSG BASE", PROF, "timeline", "Contesto base.")
    assert r["fonte"] == "template" and r["msg"] == "MSG BASE"
    assert "Compra sempre sessioni singole" in r["contesto"]


def test_usa_la_risposta_di_claude(monkeypatch):
    monkeypatch.setattr(ai, "_chiama", lambda *a, **k: {"riassunto": ["r1", "r2", "r3", "r4"], "messaggio": "Ciao Anna!",
                                                         "tag": ["Compra singole", "x", "y"]})
    r = ai.personalizza("client", "Anna Rossi", "rinnovo", "MSG BASE", PROF, "timeline", "")
    assert r == {"contesto": "r1\nr2\nr3", "msg": "Ciao Anna!", "tag": ["Compra singole", "x"], "fonte": "ai"}


def test_messaggio_vuoto_significa_non_contattare(monkeypatch):
    monkeypatch.setattr(ai, "_chiama", lambda *a, **k: {"riassunto": ["a", "b", "Ha chiesto di non essere contattata"],
                                                         "messaggio": "", "tag": []})
    assert ai.personalizza("client", "Anna", "x", "MSG BASE", PROF, "", "")["msg"] == ""


def test_scheda_vuota_non_chiama_claude(monkeypatch):
    chiamate = []
    monkeypatch.setattr(ai, "_chiama", lambda *a, **k: chiamate.append(1))
    ai.personalizza("client", "Anna", "x", "MSG", {"segnali": [], "fatti": {}, "ha_storico": False}, "", "")
    assert not chiamate


def test_timeline_ripulita_dai_dati_personali():
    t = ai._pulisci_timeline("Scritto da anna@x.it, tel +39 333 123 4567, id 64a1b2c3d4e5f60718293a4b\nModifica")
    assert "anna@x.it" not in t and "333" not in t and "64a1b2" not in t and "Modifica" not in t
