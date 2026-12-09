"""Esempi INVENTATI, costruiti sulla descrizione di due casi reali fatta da Andrea il 9/12/2026
(nessun dato reale). Servono a fissare il comportamento atteso."""
from boost import profilo as P

CLUB = {"listino_carnet": {1: 24, 5: 110, 10: 205, 20: 385}, "posti_per_lezione": 14}


def test_compra_sempre_singole_propone_carnet_10():
    pagamenti = [{"descrizione": "S - 1 sessione", "importo": 24.0, "stato": "OK"} for _ in range(5)]
    prof = P.costruisci({"timeline": "Client ..."}, pagamenti, [], [], CLUB)
    s = " ".join(prof["segnali"])
    assert "sessioni singole (5 acquisti)" in s
    assert "205 €" in s and "20.50 €" in s and "risparmio 35 €" in s
    assert prof["ha_storico"]


def test_carnet_da_10_gia_comprato_niente_proposta():
    pagamenti = [{"descrizione": "1 sessione", "importo": 24.0}] * 3 + [{"descrizione": "Carnet 10 sessioni", "importo": 205.0}]
    prof = P.costruisci({"timeline": ""}, pagamenti, [], [], CLUB)
    assert not any("singole" in s for s in prof["segnali"])


def test_decide_con_gli_amici_e_lezioni_serali_con_posti():
    timeline = ("Boost · Follow-up prova\nDice che compra solo se si iscrivono anche le sue amiche.\n"
                "Ultima sessione 19:30")
    orari = ["19:30", "20:30", "19:30", "18:30"]
    sett = [{"giorno": 10, "ora": "19:30", "prenotati": 10}, {"giorno": 10, "ora": "20:30", "prenotati": 11},
            {"giorno": 11, "ora": "07:00", "prenotati": 14}]
    prof = P.costruisci({"timeline": timeline}, [], orari, sett, CLUB)
    s = " ".join(prof["segnali"])
    assert "gruppo" in prof["fatti"]["temi"]
    assert "chiedere cosa hanno deciso" in s
    assert "di sera" in s and "3-4 posti liberi" in s


def test_senza_capienza_non_inventa_posti():
    prof = P.costruisci({"timeline": ""}, [], ["19:30"] * 3, [{"ora": "19:30", "prenotati": 10}],
                        {**CLUB, "posti_per_lezione": None})
    assert not any("posti" in s for s in prof["segnali"])


def test_fasce():
    assert P.fascia("07:00") == "mattina" and P.fascia("13:15") == "pausa pranzo"
    assert P.fascia("19:30") == "sera" and P.fascia("boh") is None
