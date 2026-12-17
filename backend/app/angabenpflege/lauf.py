"""Der Auftrag "Titel und Autor glätten" (BF-130, Wiki-Auszüge in ihre Sammlung: BF-133): jedes Buch, das die Regeln noch nicht gesehen haben, einmal durch
`regeln.glaetten`, mit dem Text des Buchs als Beleg für Umlaute. Von Hand bearbeitete Bücher bleiben, wie sie sind. Was
gesehen ist, steht in `angaben_geglaettet`; so geht der Lauf nach einem Neustart weiter, und ein neues Buch kommt beim
nächsten Anstoß dran (nach dem Hinzufügen und beim Start). Danach ziehen die Dateinamen in der Kellerwolke nach."""

from __future__ import annotations

import asyncio
import logging
from collections import Counter, defaultdict

from backend.app.ablage.umbenennen import umbenennen
from backend.app.angabenpflege.regeln import (REGELSTAND, Bekannte, Sammlungsbild, Schreibweisen, autor_glatt, bandtitel, glaetten,
                                              zugehoerigkeit)
from backend.app.annahme.eintragen import autoren_verknuepfen, verknuepft
from backend.app.core.config import settings
from backend.app.core.database import db
from backend.app.einrichtung.auftrag import Auftrag
from backend.app.einrichtung.modelle import Teil
from backend.app.services import sammlungsname
from backend.app.services.sammlungsfinder import normiert
from backend.app.services.storage import load_fulltext

logger = logging.getLogger("buecherfreunde.angabenpflege")
JE_STUECK = 40                       # so viele Bücher je Schritt
UNGESEHEN = "NOT EXISTS (SELECT 1 FROM angaben_geglaettet g WHERE g.buch_id = b.id AND g.regelstand >= ?)"
SAMMLUNG_AB = 10                     # so viele Bände braucht eine Sammlung, damit Ausreißer zu ihr finden (BF-135)
BEKANNT_AB = 2                       # ein Autorenname gilt als bekannt, wenn so viele Bücher ihn tragen


async def bekannte_autoren() -> Bekannte:
    """Jeder Autorenname mit der Zahl seiner Bücher; ein Autor mit Angaben aus einem Lexikon zählt mindestens BEKANNT_AB.
    Ein bloßer Eintrag der Autorenliste zählt nicht: dort stehen auch Titel, die einmal im Autorenfeld standen (BF-146)."""
    zahl: Bekannte = {}
    for z in await db.fetch_all("SELECT author FROM books WHERE author != ''"):
        for name in z["author"].split(","):
            if n := normiert(name):
                zahl[n] = zahl.get(n, 0) + 1
    for z in await db.fetch_all("SELECT name FROM authors WHERE wikidata_id != '' OR biography != ''"):
        n = normiert(z["name"])
        zahl[n] = max(zahl.get(n, 0), BEKANNT_AB)
    return {n: k for n, k in zahl.items() if k >= BEKANNT_AB}


def _vorzug(form: str) -> tuple[int, int]:
    """Bei gleich vielen Büchern: Akzente und Leerzeichen nach Punkten gewinnen ("Mustré" vor "Mustre", "K. H." vor "K.H.")."""
    return sum(1 for z in form if ord(z) > 127), form.count(". ")


async def schreibweisen() -> Schreibweisen:
    """Je Autorenname (normiert) die Schreibweise, die die meisten Bücher tragen."""
    zahl: dict[str, Counter[str]] = defaultdict(Counter)
    for z in await db.fetch_all("SELECT author FROM books WHERE author != ''"):
        for name in z["author"].split(","):
            if (form := " ".join(name.split())) and (n := normiert(form)):
                zahl[n][form] += 1
    return {n: max(formen, key=lambda f: (formen[f], *_vorzug(f))) for n, formen in zahl.items()}


async def sammlungsbilder() -> list[Sammlungsbild]:
    """Jede Sammlung ab SAMMLUNG_AB Bänden oder mit bekannten Bänden aus einer Quelle, mit den Autoren und Bandtiteln, die
    größte zuerst."""
    aus = []
    for s in await db.fetch_all("""SELECT c.id, c.name, c.art, COUNT(b.id) AS n FROM collections c LEFT JOIN books b ON b.sammlung_id = c.id
                                   GROUP BY c.id HAVING n >= ? OR EXISTS (SELECT 1 FROM reihe_band r WHERE r.sammlung_id = c.id)
                                   ORDER BY n DESC""", (SAMMLUNG_AB,)):
        autoren = {normiert(x) for z in await db.fetch_all("""SELECT author FROM books WHERE sammlung_id = ?
                                                              UNION SELECT autor FROM reihe_band WHERE sammlung_id = ?""", (s["id"], s["id"]))
                   for x in (z["author"] or "").split(",") if normiert(x)}
        baende = {bandtitel(z["titel"]): str(z["nummer"]) for z in await db.fetch_all(
            "SELECT titel, nummer FROM reihe_band WHERE sammlung_id = ? ORDER BY nummer DESC", (s["id"],)) if bandtitel(z["titel"])}
        aus.append(Sammlungsbild(id=s["id"], name=sammlungsname.reihe(s["name"]), autoren=autoren, baende=baende, art=s["art"]))
    return aus


class Glaetten(Auftrag):
    art = "angabenglaetten"
    was = "Titel und Autor glätten"

    def __init__(self) -> None:
        super().__init__()
        self._anstoss = asyncio.Lock()
        self._bekannte: Bekannte | None = None
        self._schreibweisen: Schreibweisen | None = None
        self._bilder: list[Sammlungsbild] | None = None

    def abstand_s(self) -> float:
        return 0

    async def _offen(self) -> int:
        return (await db.fetch_one(f"SELECT COUNT(*) AS n FROM books b WHERE {UNGESEHEN}", (REGELSTAND,)))["n"]

    async def zaehlen(self) -> tuple[int, int, list[Teil]]:
        gesamt = (await db.fetch_one("SELECT COUNT(*) AS n FROM books"))["n"]
        geaendert = (await db.fetch_one("SELECT COUNT(*) AS n FROM angaben_geglaettet WHERE gruende != ''"))["n"]
        fertig = gesamt - await self._offen()
        return gesamt, fertig, [Teil(schluessel="fertig", name="Gesehen", gesamt=gesamt, fertig=fertig),
                                Teil(schluessel="geaendert", name="Geglättet", gesamt=gesamt, fertig=geaendert)]

    async def anstossen(self) -> None:
        async with self._anstoss:
            if self.laeuft:
                return
            z = await self.zeile()
            if z is not None and z["stand"] == "pause" and z["grund"] == "Angehalten":
                return
            if await self._offen():
                self._bekannte = None
                self._schreibweisen = None
                self._bilder = None
                await self.beginnen()

    async def naechstes(self) -> bool:
        zeilen = await db.fetch_all("""SELECT id, hash, title, author, file_name, sammlung_id, manuell_bearbeitet FROM books b
                                       WHERE {UNGESEHEN} ORDER BY id LIMIT ?""".format(UNGESEHEN=UNGESEHEN), (REGELSTAND, JE_STUECK))
        if not zeilen:
            return False
        if self._bekannte is None:
            self._bekannte = await bekannte_autoren()
            self._schreibweisen = await schreibweisen()
        if self._bilder is None:
            self._bilder = await sammlungsbilder()
        for z in zeilen:
            gruende = ""
            text = await asyncio.to_thread(load_fulltext, z["hash"]) or ""
            g = glaetten(z["title"] or "", z["author"] or "", text, self._bekannte, self._schreibweisen)
            if g.wiki and z["sammlung_id"] is None and (sammlung := await self._wikisammlung()):
                await db.execute("UPDATE books SET sammlung_id = ? WHERE id = ?", (sammlung, z["id"]))
            elif z["sammlung_id"] is None and (zu := zugehoerigkeit(*self._angaben(z, g), z["file_name"] or "", text, self._bilder)):
                await db.execute("UPDATE books SET sammlung_id = ?, band_nummer = CASE WHEN ? != '' THEN ? ELSE band_nummer END WHERE id = ?",
                                 (zu.sammlung, zu.band, zu.band, z["id"]))
                logger.info("Buch %s in Sammlung %s (%s)", z["id"], zu.sammlung, ", ".join(zu.merkmale))
                gruende = "In Sammlung"
            if z["manuell_bearbeitet"] and autor_glatt(z["author"] or "") == "" and (z["author"] or "").strip():
                await db.execute("UPDATE books SET author = '' WHERE id = ?", (z["id"],))   # ein Platzhalter ist keine Entscheidung
                gruende = ", ".join([x for x in [gruende, "Platzhalter als Autor entfernt"] if x])
            if not z["manuell_bearbeitet"]:
                if (g.titel, g.autor) != (z["title"] or "", z["author"] or "") and g.titel.strip():
                    await db.execute("UPDATE books SET title = ?, author = ?, updated_at = datetime('now') WHERE id = ?", (g.titel, g.autor, z["id"]))
                    if g.autor != (z["author"] or ""):
                        await autoren_verknuepfen(z["id"], g.autor)
                    gruende = ", ".join([x for x in [gruende, *g.gruende] if x])
            feld = (await db.fetch_one("SELECT author FROM books WHERE id = ?", (z["id"],)))["author"] or ""
            if not await verknuepft(z["id"], feld):         # auch von Hand bearbeitete: die Verknüpfung folgt dem Feld
                await autoren_verknuepfen(z["id"], feld)
                gruende = ", ".join([x for x in [gruende, "Autoren verknüpft"] if x])
            alt = await db.fetch_one("SELECT gruende FROM angaben_geglaettet WHERE buch_id = ?", (z["id"],))
            gruende = ", ".join(dict.fromkeys(g for g in ((alt["gruende"] if alt else "") + ", " + gruende).split(", ") if g))
            await db.execute("INSERT OR REPLACE INTO angaben_geglaettet (buch_id, gruende, regelstand) VALUES (?, ?, ?)", (z["id"], gruende, REGELSTAND))
        await db.commit()
        return True

    @staticmethod
    def _angaben(z, g) -> tuple[str, str]:
        """Titel und Autor, an denen sich die Sammlung zeigt: die geglätteten, bei von Hand bearbeiteten die eigenen."""
        if z["manuell_bearbeitet"] or not g.titel.strip():
            return z["title"] or "", z["author"] or ""
        return g.titel, g.autor

    async def _wikisammlung(self) -> int | None:
        """Die Sammlung für Wiki-Auszüge (Einstellung wiki_sammlung), angelegt beim ersten Fund."""
        name = settings.wiki_sammlung.strip()
        if not name:
            return None
        z = await db.fetch_one("SELECT id FROM collections WHERE name = ?", (name,))
        if z:
            return z["id"]
        c = await db.execute("INSERT INTO collections (name, description, color) VALUES (?, 'Auszüge aus Wikis', '#64748b')", (name,))
        logger.info("Sammlung %s angelegt", name)
        return c.lastrowid

    async def danach(self) -> None:
        await umbenennen.anstossen()


glaetten_lauf = Glaetten()
