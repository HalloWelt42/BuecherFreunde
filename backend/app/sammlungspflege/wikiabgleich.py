"""Der Auftrag "Mit dem Wiki abgleichen" (BF-129): liest für jeden Band einer Sammlung die Seite im Wiki ihrer Reihe
(quellen/reihenwiki.py) und legt Titel und Autor als Band der Quelle ab (`reihe_band`, Quelle `reihenwiki`). Daraus schlägt die
Pflege Autor und Schreibweise des Titels vor (sammlungspflege/regeln.py), und die Lücken zeigen den Titel fehlender Bände.

Welches Wiki, welche Seite je Band und wie die Felder heißen, steht je Sammlung in `reihe_wiki`; nichts davon ist fest. Gelesen
werden die Bände vom kleinsten bis zum größten, den die Sammlung hat, also auch die fehlenden. Wie alle Aufträge
(einrichtung/auftrag.py) ist er sichtbar, lässt sich anhalten und fortsetzen und macht nach einem Neustart weiter; je Band steht
der Stand in `reihe_wiki_band`. Den Abstand zwischen zwei Seiten hält der gemeinsame Takt der Quellen, nicht der Auftrag."""

from __future__ import annotations

import asyncio
import logging
import time
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, field_validator

from backend.app.core.database import db
from backend.app.einrichtung.auftrag import Auftrag
from backend.app.einrichtung.modelle import Teil
from backend.app.luecken.speicher import WIKI
from backend.app.luecken.sprachen import hauptsprache
from backend.app.quellen import reihenwiki
from backend.app.quellen.fehler import Abgewiesen, QuelleFehler, ruhig

logger = logging.getLogger("buecherfreunde.sammlungspflege")
TEILE = (("fertig", "Gelesen"), ("fehlt", "Keine Seite"), ("fehler", "Nicht gelesen"))
ABGEWIESEN = "Vom Wiki abgewiesen"
PAUSE_OHNE_ANGABE_S = 900                                  # so lange Ruhe, wenn das Wiki keine Frist nennt
BAENDE_HOECHSTENS = 20000                                  # so weit spannt sich keine Reihe; schützt vor einem verlesenen Band


class Wikieinstellung(BaseModel):
    adresse: str = Field(max_length=500)
    seite: str = Field(max_length=200)
    titel_feld: str = Field(default="Titel", min_length=1, max_length=60)
    autor_feld: str = Field(default="Autor", min_length=1, max_length=60)

    @field_validator("adresse")
    @classmethod
    def _adresse(cls, v: str) -> str:
        teile = urlsplit(v.strip())
        if teile.scheme != "https" or not teile.hostname:
            raise ValueError("eine Adresse mit https:// und einem Rechner, etwa https://wiki.example/wiki/")
        return v.strip()

    @field_validator("seite")
    @classmethod
    def _seite(cls, v: str) -> str:
        if reihenwiki.PLATZHALTER not in v:
            raise ValueError("der Seitenname braucht {band} an der Stelle der Nummer, etwa Heft {band}")
        return v.strip()


class Wikistand(BaseModel):
    """Einstellung und Fortschritt einer Sammlung."""

    einstellung: Wikieinstellung | None = None
    gesamt: int = 0
    fertig: int = 0
    fehlt: int = 0
    fehler: int = 0
    laeuft: bool = False


class KeineBaende(ValueError):
    pass


# -- Einstellung -----------------------------------------------------------------------------------------------------------

async def einstellung(sammlung_id: int) -> Wikieinstellung | None:
    z = await db.fetch_one("SELECT adresse, seite, titel_feld, autor_feld FROM reihe_wiki WHERE sammlung_id = ?", (sammlung_id,))
    return Wikieinstellung(**z) if z else None


async def einstellen(sammlung_id: int, e: Wikieinstellung | None) -> None:
    """Ohne Einstellung ist das Wiki der Sammlung vergessen, samt dem, was es wusste."""
    async with db.einheit():
        if e is None:
            await db.execute("DELETE FROM reihe_wiki WHERE sammlung_id = ?", (sammlung_id,))
            await db.execute("DELETE FROM reihe_wiki_band WHERE sammlung_id = ?", (sammlung_id,))
            await db.execute("DELETE FROM reihe_band WHERE sammlung_id = ? AND quelle = ?", (sammlung_id, WIKI))
            return
        await db.execute("""INSERT INTO reihe_wiki (sammlung_id, adresse, seite, titel_feld, autor_feld) VALUES (?, ?, ?, ?, ?)
                            ON CONFLICT(sammlung_id) DO UPDATE SET adresse = excluded.adresse, seite = excluded.seite,
                            titel_feld = excluded.titel_feld, autor_feld = excluded.autor_feld,
                            geaendert_am = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')""",
                         (sammlung_id, e.adresse, e.seite, e.titel_feld, e.autor_feld))


async def _sprache(sammlung_id: int) -> str:
    zeilen = await db.fetch_all("SELECT language FROM books WHERE sammlung_id = ?", (sammlung_id,))
    return hauptsprache(z["language"] or "" for z in zeilen)


async def _spanne(sammlung_id: int) -> range:
    zeilen = await db.fetch_all("SELECT band_nummer FROM books WHERE sammlung_id = ?", (sammlung_id,))
    nummern = [int(z["band_nummer"]) for z in zeilen if (z["band_nummer"] or "").isdigit() and 0 < int(z["band_nummer"]) <= BAENDE_HOECHSTENS]
    return range(min(nummern), max(nummern) + 1) if nummern else range(0)


# -- Auftrag ---------------------------------------------------------------------------------------------------------------

class Wikiabgleich(Auftrag):
    art = "reihenwiki"
    was = "Mit dem Wiki der Reihe abgleichen"

    def __init__(self) -> None:
        super().__init__()
        self._abstaende: dict[str, float] = {}

    def abstand_s(self) -> float:
        return 0.0                                         # den Abstand je Anfrage hält der Takt der Quelle

    async def zaehlen(self) -> tuple[int, int, list[Teil]]:
        je = {z["stand"]: z["n"] for z in await db.fetch_all("SELECT stand, COUNT(*) AS n FROM reihe_wiki_band GROUP BY stand")}
        gesamt = sum(je.values())
        return gesamt, gesamt - je.get("offen", 0), [Teil(schluessel=k, name=n, gesamt=gesamt, fertig=je.get(k, 0)) for k, n in TEILE]

    async def abgleichen(self, sammlung_id: int) -> Wikistand:
        """Alle Bände der Sammlung (wieder) zum Lesen vormerken und den Auftrag anstoßen."""
        if await einstellung(sammlung_id) is None:
            raise KeineBaende("Für diese Sammlung ist kein Wiki eingetragen")
        spanne = await _spanne(sammlung_id)
        if not spanne:
            raise KeineBaende("Kein Buch der Sammlung hat einen Band")
        async with db.einheit():
            await db.execute_many("""INSERT INTO reihe_wiki_band (sammlung_id, nummer) VALUES (?, ?)
                                     ON CONFLICT(sammlung_id, nummer) DO UPDATE SET stand = 'offen', grund = ''""",
                                  [(sammlung_id, n) for n in spanne])
        z = await self.zeile()
        if not self.laeuft:
            await (self.fortsetzen() if z and z["stand"] in ("pause", "fehler", "wartet") else self.beginnen())
        return await stand(sammlung_id)

    async def naechstes(self) -> bool:
        z = await db.fetch_one("SELECT sammlung_id, nummer, grund FROM reihe_wiki_band WHERE stand = 'offen' ORDER BY grund <> '', sammlung_id, nummer LIMIT 1")
        if z is None:
            return False
        sammlung_id, nummer = z["sammlung_id"], z["nummer"]
        e = await einstellung(sammlung_id)
        if e is None:                                      # inzwischen ausgetragen
            await db.execute("DELETE FROM reihe_wiki_band WHERE sammlung_id = ?", (sammlung_id,))
            await db.commit()
            return True
        try:
            if e.adresse not in self._abstaende:
                self._abstaende[e.adresse] = await reihenwiki.abstand(e.adresse)
            funde = await reihenwiki.band(e.adresse, e.seite, nummer, e.titel_feld, e.autor_feld, self._abstaende[e.adresse])
        except QuelleFehler as f:
            if isinstance(f, Abgewiesen):                  # erst alle anderen, dann noch einmal: eine Seite hält nicht den Rest auf (BF-160)
                await self._band(sammlung_id, nummer, "fehler" if z["grund"] else "offen", ABGEWIESEN)
            if ruhig(f):
                await self._abwarten(f)
                return True
            await self._band(sammlung_id, nummer, "fehler", f.grund)
            return True
        if funde is None:
            await self._band(sammlung_id, nummer, "fehlt", "")
            return True
        async with db.einheit():
            await db.execute("""INSERT INTO reihe_band (sammlung_id, sprache, nummer, titel, autor, quelle) VALUES (?, ?, ?, ?, ?, ?)
                                ON CONFLICT(sammlung_id, sprache, nummer) DO UPDATE SET titel = excluded.titel, autor = excluded.autor,
                                quelle = excluded.quelle, isbn = '', jahr = NULL""",
                             (sammlung_id, await _sprache(sammlung_id), nummer, funde.titel, "; ".join(funde.autoren), WIKI))
            await db.execute("UPDATE reihe_wiki_band SET stand = 'fertig', grund = '' WHERE sammlung_id = ? AND nummer = ?", (sammlung_id, nummer))
        return True

    async def _abwarten(self, f: QuelleFehler) -> None:
        """Bittet das Wiki um Ruhe, wartet der Auftrag sichtbar und macht danach von selbst weiter (BF-129: es wies nach 74 Seiten ab)."""
        bis = f.bis or time.time() + PAUSE_OHNE_ANGABE_S
        await self._setzen("laeuft", f"Das Wiki: {f.grund}, geht danach von selbst weiter")
        await asyncio.sleep(max(1.0, bis - time.time()))
        await self._setzen("laeuft")

    @staticmethod
    async def _band(sammlung_id: int, nummer: int, stand_: str, grund: str) -> None:
        await db.execute("UPDATE reihe_wiki_band SET stand = ?, grund = ? WHERE sammlung_id = ? AND nummer = ?", (stand_, grund, sammlung_id, nummer))
        await db.commit()


wikiabgleich = Wikiabgleich()


async def stand(sammlung_id: int) -> Wikistand:
    je = {z["stand"]: z["n"] for z in await db.fetch_all("SELECT stand, COUNT(*) AS n FROM reihe_wiki_band WHERE sammlung_id = ? GROUP BY stand",
                                                         (sammlung_id,))}
    offen = je.get("offen", 0)
    return Wikistand(einstellung=await einstellung(sammlung_id), gesamt=sum(je.values()), fertig=je.get("fertig", 0), fehlt=je.get("fehlt", 0),
                     fehler=je.get("fehler", 0), laeuft=bool(offen) and wikiabgleich.laeuft)


async def quellbaende(sammlung_id: int) -> dict[int, tuple[str, str]]:
    """Was das Wiki je Band weiß: Nummer -> (Titel, Autor)."""
    zeilen = await db.fetch_all("SELECT nummer, titel, autor FROM reihe_band WHERE sammlung_id = ? AND quelle = ?", (sammlung_id, WIKI))
    return {z["nummer"]: (z["titel"], z["autor"]) for z in zeilen}
