from boost import sync as Y

T = {"sez": "followup", "fatto": True, "fatto_alle": "2026-12-09T10:32:00+01:00", "msg": "Ciao Anna, com'è andata?",
     "esito": "", "commento": "", "richiamo": None, "sync": None}


def test_fatto_da_solo_genera_commento_whatsapp_inviato():
    assert Y.da_sincronizzare(T)
    testo = Y.testo(T, "Chiara")
    assert testo.startswith("WhatsApp inviato da Chiara il 09/12 alle 10:32.")
    assert "«Ciao Anna, com'è andata?»" in testo
    assert Y.titolo(T) == "Boost · Follow-up prova"


def test_non_lavorata_o_gia_sincronizzata():
    assert not Y.da_sincronizzare({**T, "fatto": False})
    assert not Y.da_sincronizzare({**T, "sync": "2026-12-09T21:30:00"})


def test_esito_commento_richiamo_e_aggiornamento():
    t = {**T, "esito": "Risposto", "commento": "ne parla con le amiche", "richiamo": "2026-12-17", "sez": "richiamo",
         "origine": "followup"}
    testo = Y.testo(t, "Chiara", aggiornamento=True)
    assert testo.startswith("Aggiornamento.")
    assert "Esito: Risposto." in testo and "Note di Chiara: ne parla con le amiche" in testo
    assert testo.endswith("Da ricontattare gio 17/12.")
    assert Y.titolo(t) == "Boost · Follow-up prova"
