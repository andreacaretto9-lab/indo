"""Template dei messaggi WhatsApp. Testi approvati nel primo giro del 9/12/2026: da far rileggere ad Andrea.

Niente LLM: i template bastano. Se in futuro serve personalizzare (es. usare le note in scheda),
aggiungere una funzione che chiama Claude e ricade su questi testi in caso di errore.
"""
from __future__ import annotations

from .config import cfg


def _c():
    return cfg()["club"]


def nome_proprio(nome: str) -> str:
    return (nome or "").split()[0].capitalize() if nome else ""


def prova(nome: str, ora: str, quando: str = "domani") -> str:
    """quando = "domani", "lunedì", ... (le prove si confermano il giorno lavorativo prima)."""
    c = _c()
    return (f"Ciao {nome_proprio(nome)}! Sono {c['firma']} di {c['nome']} 🥊 Ti aspettiamo {quando} alle {ora} per la tua "
            f"prima sessione. Siamo in {c['indirizzo']}, {c['parcheggio']}. Porta abbigliamento comodo, scarpe da ginnastica "
            "pulite e una borraccia: guanti e fasciature sono inclusi nella tua offerta. Arriva 10 minuti prima così ti "
            "sistemiamo con calma. Se hai un imprevisto scrivimi qui e spostiamo la prova. A presto!")


def followup(nome: str, passo: int, offerta_scade: str | None = None) -> str:
    n, c = nome_proprio(nome), _c()
    if passo == 0:
        return (f"Ciao {n}, sono {c['firma']} di {c['nome']}! Grazie per essere venuta/o oggi: com'è andata la prima "
                "sessione? Se vuoi continuare ti spiego i piani più adatti a te e ti tengo già un posto per la prossima volta.")
    if offerta_scade:
        return (f"Ciao {n}, sono {c['firma']} di {c['nome']}! Com'è andata dopo la prima sessione? 😄 Ti scrivo perché la "
                f"tua offerta scade {offerta_scade}: se vuoi ti tengo già un posto per la prossima settimana, dimmi tu che "
                "giorno ti torna meglio.")
    if passo >= 7:
        return (f"Ciao {n}, sono {c['firma']} di {c['nome']}! Ti scrivo un'ultima volta per sapere com'è andata la tua prima "
                "sessione: se hai voglia di continuare, questa settimana posso riservarti una seconda lezione e raccontarti "
                "il piano più adatto a te. Fammi sapere!")
    return (f"Ciao {n}, sono {c['firma']} di {c['nome']}! Hai avuto modo di pensarci dopo la tua prima sessione? Se vuoi ti "
            "spiego le opzioni in due minuti e ti prenoto già la prossima lezione 🥊")


def web_offer(nome: str, orari: list[str]) -> str:
    n, c = nome_proprio(nome), _c()
    o = " e ".join(orari[:2]) if orari else "diversi orari liberi"
    return (f"Ciao {n}, sono {c['firma']} di {c['nome']}! La tua sessione di prova con guanti e fasciature ti aspetta ancora 🥊 "
            f"Questa settimana ho posti {o}. Ti blocco uno di questi? Basta rispondere qui.")


def client(nome: str, residue: int) -> str:
    n, c = nome_proprio(nome), _c()
    if residue == 0:
        inizio = f"Ho visto che hai finito il tuo pacchetto, complimenti per la costanza 💪"
    elif residue == 1:
        inizio = "Ti resta un'ultima sessione del tuo pacchetto: com'è andata finora?"
    else:
        inizio = f"Ti restano {residue} sessioni del tuo pacchetto: com'è andata finora?"
    return (f"Ciao {n}, sono {c['firma']} di {c['nome']}! {inizio} Se ti stai trovando bene, il passo giusto è l'abbonamento: "
            "il costo a sessione scende rispetto ai pacchetti e hai il posto sempre garantito. Ti spiego volentieri le "
            "opzioni, anche alla tua prossima lezione 🥊")


def carrello(nome: str, prodotto: str) -> str:
    n, c = nome_proprio(nome), _c()
    return (f"Ciao {n}, sono {c['firma']} di {c['nome']}! Ho visto che stavi attivando {prodotto} ma il pagamento non si è "
            "concluso. Ti serve una mano? Lo sistemiamo insieme al club in un minuto, oppure scrivimi qui e ti aiuto io.")


def pagamento(nome: str, importo: str) -> str:
    n, c = nome_proprio(nome), _c()
    return (f"Ciao {n}, sono {c['firma']} di {c['nome']}! Ti scrivo solo perché il pagamento del tuo abbonamento di questo "
            f"mese ({importo}) non è andato a buon fine: succede spesso con una carta scaduta o con un limite raggiunto. "
            "Quando passi al club lo sistemiamo in un minuto. Grazie mille!")


def inattivo(nome: str, dal: str, nuovo: bool) -> str:
    n, c = nome_proprio(nome), _c()
    if nuovo:
        return (f"Ciao {n}, sono {c['firma']} di {c['nome']}! Hai iniziato da poco e le prime settimane sono quelle in cui "
                f"nasce l'abitudine: non ti vediamo dal {dal}, va tutto bene? Se vuoi ti prenoto io la prossima sessione, "
                "dimmi giorno e orario che ti tornano 🥊")
    return (f"Ciao {n}, sono {c['firma']} di {c['nome']}! Non ti vediamo al sacco dal {dal} e ci manchi 🥊 Tutto ok? Ti va "
            "se ti prenoto una sessione questa settimana? Dimmi giorno e orario che ti tornano e ci penso io.")


def bentornato(nome: str, ora: str) -> str:
    n, c = nome_proprio(nome), _c()
    return (f"Ciao {n}, sono {c['firma']} di {c['nome']}! Ho visto che oggi alle {ora} torni al sacco: che bello, ti "
            "aspettiamo! 🥊 Se ti va, a fine lezione fissiamo insieme le prossime sessioni così non perdi il ritmo.")


def richiamo(nome: str, nota: str | None) -> str:
    n, c = nome_proprio(nome), _c()
    return (f"Ciao {n}, sono {c['firma']} di {c['nome']}! Come d'accordo ti riscrivo oggi"
            + (" per sapere come hai deciso" if nota else "") + ". Hai avuto modo di pensarci? Dimmi tu, "
            "ti tengo volentieri un posto per la prossima sessione 🥊")
