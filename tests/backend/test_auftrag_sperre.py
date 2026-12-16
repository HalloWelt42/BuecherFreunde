"""Ein Auftrag wartet, wenn die Datenbank belegt ist, statt mit Fehler zu enden."""

import sqlite3

from backend.app.core.config import settings
from backend.app.einrichtung.auftrag import Auftrag


class Probe(Auftrag):
    art = "probe"
    was = "Probe"

    def __init__(self, fehler: int) -> None:
        super().__init__()
        self.fehler, self.aufrufe = fehler, 0

    async def zaehlen(self):
        return 0, 0, []

    async def naechstes(self) -> bool:
        self.aufrufe += 1
        if self.aufrufe <= self.fehler:
            raise sqlite3.OperationalError("database is locked")
        return True


async def test_wartet_und_versucht_erneut(monkeypatch):
    monkeypatch.setattr(settings, "auftrag_sperre_warten_s", 0)
    p = Probe(fehler=2)
    assert await p._mit_geduld() is True and p.aufrufe == 3


async def test_gibt_nach_allen_versuchen_auf(monkeypatch):
    monkeypatch.setattr(settings, "auftrag_sperre_warten_s", 0)
    p = Probe(fehler=99)
    try:
        await p._mit_geduld()
    except sqlite3.OperationalError:
        pass
    else:
        raise AssertionError("hätte aufgeben müssen")
    assert p.aufrufe == settings.auftrag_sperre_versuche
