import json
from datetime import date
from pathlib import Path

import pytest

from boost.richiami import trova_richiamo

DATI = json.loads((Path(__file__).parent / "casi_richiami.json").read_text(encoding="utf-8"))
OGGI = date.fromisoformat(DATI["oggi"])


@pytest.mark.parametrize("testo,atteso", DATI["casi"])
def test_casi(testo, atteso):
    r = trova_richiamo(testo, OGGI)
    assert (r.isoformat() if r else None) == atteso
