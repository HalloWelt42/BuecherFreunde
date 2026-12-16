"""Der Auftrag "Dateinamen in der Kellerwolke nachziehen" (BF-129): der Name einer Datei folgt aus Titel und Autor des Buchs
(ablage/namen.py), gesetzt bisher nur beim Ablegen. Ändern sich Titel oder Autor (Bearbeiten, Angaben prüfen), stimmt er nicht
mehr; dieser Auftrag benennt jede solche Datei um und zieht sie, wenn sich der Anfangsbuchstabe ändert, ins richtige Fach.

Was abweicht, rechnet er jedes Mal aus den Büchern und `ablage_datei` aus (eine Wahrheit, keine eigene Liste). Angestoßen nach
jeder Änderung von Titel oder Autor und beim Start; wie alle Aufträge sichtbar, anhaltbar, nach einem Neustart weiter. Eine Datei,
die sich nicht umbenennen lässt, bleibt in diesem Lauf mit ihrem Grund liegen und hält die anderen nicht auf."""

from __future__ import annotations

import asyncio
import logging

from pydantic import BaseModel

from backend.app.ablage.namen import ablageort
from backend.app.ablage.wolke import WolkeFehler, wolke
from backend.app.core.config import settings
from backend.app.core.database import db
from backend.app.einrichtung.auftrag import Auftrag, Ruhen
from backend.app.einrichtung.modelle import Teil

logger = logging.getLogger("buecherfreunde.ablage")


class Abweichung(BaseModel):
    buch: int
    hash: str
    knoten: str
    fach: str
    name: str                              # der richtige Name
    titel: str
    autor: str


async def abweichungen() -> list[Abweichung]:
    """Jede Hauptdatei, deren Name oder Fach nicht mehr zu Titel und Autor passt."""
    zeilen = await db.fetch_all("""SELECT b.id, b.hash, b.title, b.author, b.file_name, b.file_format, a.knoten, a.name, a.pfad
                                   FROM books b JOIN ablage_datei a ON a.hash = b.hash ORDER BY b.id""")
    aus = []
    for z in zeilen:
        fach, name = ablageort(z["id"], z["title"], z["author"], z["file_name"], z["file_format"])
        im_fach = not z["pfad"] or f"/Bücher/{fach}/" in z["pfad"]
        if name != z["name"] or not im_fach:
            aus.append(Abweichung(buch=z["id"], hash=z["hash"], knoten=z["knoten"], fach=fach, name=name, titel=z["title"] or "", autor=z["author"] or ""))
    return aus


class Umbenennen(Auftrag):
    art = "ablagenamen"
    was = "Dateinamen in der Kellerwolke nachziehen"

    def __init__(self) -> None:
        super().__init__()
        self._liegen: dict[int, str] = {}             # in diesem Lauf gescheitert: Buch -> Grund
        self._anstoss = asyncio.Lock()

    def abstand_s(self) -> float:
        return settings.ablage_umbenennen_abstand_s

    async def zaehlen(self) -> tuple[int, int, list[Teil]]:
        gesamt = int((await self.angaben()).get("gesamt", 0))
        offen = len([a for a in await abweichungen() if a.buch not in self._liegen])
        fertig = max(0, gesamt - offen - len(self._liegen))
        return gesamt, gesamt - offen, [Teil(schluessel="fertig", name="Umbenannt", gesamt=gesamt, fertig=fertig),
                                        Teil(schluessel="fehler", name="Nicht umbenannt", gesamt=gesamt, fertig=len(self._liegen))]

    async def anstossen(self) -> None:
        """Gibt es abweichende Namen und läuft er nicht (und ist nicht von Hand angehalten): ein neuer Lauf."""
        async with self._anstoss:
            if self.laeuft or not wolke.bereit:
                return
            z = await self.zeile()
            if z is not None and z["stand"] == "pause" and z["grund"] == "Angehalten":
                return
            n = len(await abweichungen())
            if n:
                self._liegen = {}
                await self.beginnen(gesamt=n)

    async def naechstes(self) -> bool:
        offen = [a for a in await abweichungen() if a.buch not in self._liegen]
        if not offen:
            return False
        a = offen[0]
        try:
            ordner = await wolke.ordner(f"{settings.ablage_ordner}/Bücher/{a.fach}")
            k = await wolke.umziehen(a.knoten, ordner["id"], a.name)
            await wolke.felder(a.knoten, {"buch": a.buch, "titel": a.titel, "autor": a.autor})
        except WolkeFehler as f:
            if not f.status or f.status >= 500:
                raise Ruhen(f"Die Kellerwolke antwortet nicht: {f.meldung}") from f
            self._liegen[a.buch] = f.meldung
            logger.info("Datei von Buch %s nicht umbenannt: %s", a.buch, f)
            return True
        await db.execute("UPDATE ablage_datei SET name = ?, pfad = ? WHERE hash = ?", (k.get("name", a.name), k.get("pfad", ""), a.hash))
        await db.commit()
        return True


umbenennen = Umbenennen()

