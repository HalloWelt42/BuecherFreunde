"""Der Auftrag "Titel mit der KI glätten" (BF-129): die lokale KI über die Leitstelle sieht die Titel einer Sammlung und
verbessert nur offensichtliche Fehler der Schreibweise (Umschrift wie "Gluecks", falsche Großschreibung, Tippfehler, Reste von
Dateinamen). Gebündelt zu `KI_TITEL_JE_ANFRAGE` Titeln, mit Vorrang Hintergrund und Geduld, wenn die Leitstelle gerade nicht kann.

Die Antwort ändert nichts am Buch: sie steht in `pflege_ki_titel` und erscheint in "Angaben prüfen" als Vorschlag der KI, solange
der Titel noch derselbe ist, den die KI sah. Ein Titel laut Wiki der Reihe geht vor. Wie alle Aufträge ist er sichtbar, lässt sich
anhalten und macht nach einem Neustart weiter."""

from __future__ import annotations

import json
import logging

from pydantic import BaseModel

from backend.app.core.config import settings
from backend.app.core.database import db
from backend.app.einrichtung.auftrag import Auftrag, Ruhen
from backend.app.einrichtung.modelle import Teil
from backend.app.services.ki import KiFehler, ki

logger = logging.getLogger("buecherfreunde.sammlungspflege")
TEILE = (("fertig", "Geprüft"), ("fehler", "Nicht geprüft"))
TOKEN_JE_TITEL = 60

SYSTEM = """Du prüfst Buchtitel einer Reihe auf Fehler der Schreibweise. Verbessere nur offensichtliche Fehler:
- Umschrift statt Umlaut (ae, oe, ue, ss statt ä, ö, ü, ß), wenn das Wort auf Deutsch so nicht geschrieben wird
- falsche Großschreibung (etwa jedes Wort groß im Deutschen), Tippfehler, doppelte Leerzeichen, Unterstriche statt Leerzeichen
- Reste von Dateinamen wie Endungen oder angehängte Autorennamen
Lass alles andere genau so: Namen, Wörter in Großbuchstaben (oft Namen von Schiffen), Zahlen, Satzzeichen, Sprache, Sinn.
Im Zweifel gibst du den Titel unverändert zurück."""


class Kititel(Auftrag):
    art = "kititel"
    was = "Titel mit der KI glätten"

    def abstand_s(self) -> float:
        return settings.einordnen_abstand_s

    async def zaehlen(self) -> tuple[int, int, list[Teil]]:
        je = {z["stand"]: z["n"] for z in await db.fetch_all("SELECT stand, COUNT(*) AS n FROM pflege_ki_titel GROUP BY stand")}
        gesamt = sum(je.values())
        return gesamt, gesamt - je.get("offen", 0), [Teil(schluessel=k, name=n, gesamt=gesamt, fertig=je.get(k, 0)) for k, n in TEILE]

    async def glaetten(self, sammlung_id: int) -> int:
        """Alle Titel der Sammlung (wieder) vormerken und den Auftrag anstoßen; liefert, wie viele es sind."""
        async with db.einheit():
            await db.execute("DELETE FROM pflege_ki_titel WHERE sammlung_id = ?", (sammlung_id,))
            await db.execute("""INSERT INTO pflege_ki_titel (buch_id, sammlung_id, vorher) SELECT id, sammlung_id, title FROM books
                                WHERE sammlung_id = ? AND title != ''""", (sammlung_id,))
        n = (await db.fetch_one("SELECT COUNT(*) AS n FROM pflege_ki_titel WHERE sammlung_id = ?", (sammlung_id,)))["n"]
        z = await self.zeile()
        if n and not self.laeuft:
            await (self.fortsetzen() if z and z["stand"] in ("pause", "fehler", "wartet") else self.beginnen())
        return n

    async def naechstes(self) -> bool:
        zeilen = await db.fetch_all("""SELECT buch_id, vorher FROM pflege_ki_titel WHERE stand = 'offen'
                                       AND sammlung_id = (SELECT sammlung_id FROM pflege_ki_titel WHERE stand = 'offen' LIMIT 1)
                                       ORDER BY buch_id LIMIT ?""", (settings.ki_titel_je_anfrage,))
        if not zeilen:
            return False
        liste = [{"nr": i + 1, "titel": z["vorher"]} for i, z in enumerate(zeilen)]
        schema = {"type": "object", "additionalProperties": False, "required": ["titel"],
                  "properties": {"titel": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["nr", "titel"],
                                                                     "properties": {"nr": {"type": "integer"}, "titel": {"type": "string"}}}}}}
        try:
            roh = await ki.json_antwort(SYSTEM, json.dumps(liste, ensure_ascii=False), "titel_glaetten", schema,
                                        titel=f"Titel glätten: {len(zeilen)} ab {zeilen[0]['vorher'][:50]}", prioritaet="hintergrund",
                                        geduld=True, temperature=0.1, max_tokens=TOKEN_JE_TITEL * len(zeilen) + 200)
        except KiFehler as f:
            if f.art != "einzeln":
                raise Ruhen(f"Die KI: {f.grund}") from f
            await db.execute_many("UPDATE pflege_ki_titel SET stand = 'fehler', grund = ? WHERE buch_id = ?", [(f.grund, z["buch_id"]) for z in zeilen])
            await db.commit()
            return True
        antworten = {a.get("nr"): str(a.get("titel", "")).strip() for a in (roh or {}).get("titel", []) if isinstance(a, dict)}
        async with db.einheit():
            for i, z in enumerate(zeilen):
                neu = antworten.get(i + 1, "")
                if neu:
                    await db.execute("UPDATE pflege_ki_titel SET stand = 'fertig', titel = ?, grund = '' WHERE buch_id = ?", (neu, z["buch_id"]))
                else:
                    await db.execute("UPDATE pflege_ki_titel SET stand = 'fehler', grund = 'Die KI nannte diesen Titel nicht' WHERE buch_id = ?", (z["buch_id"],))
        return True


kititel = Kititel()


class Kistand(BaseModel):
    gesamt: int = 0
    fertig: int = 0
    fehler: int = 0
    laeuft: bool = False


async def stand(sammlung_id: int) -> Kistand:
    je = {z["stand"]: z["n"] for z in await db.fetch_all("SELECT stand, COUNT(*) AS n FROM pflege_ki_titel WHERE sammlung_id = ? GROUP BY stand",
                                                         (sammlung_id,))}
    return Kistand(gesamt=sum(je.values()), fertig=je.get("fertig", 0), fehler=je.get("fehler", 0),
                   laeuft=bool(je.get("offen")) and kititel.laeuft)


async def vorschlaege(sammlung_id: int) -> dict[int, str]:
    """Buch -> Titel der KI, nur wo der Titel noch der ist, den die KI sah, und sie etwas geändert hat."""
    zeilen = await db.fetch_all("""SELECT k.buch_id, k.titel FROM pflege_ki_titel k JOIN books b ON b.id = k.buch_id
                                   WHERE k.sammlung_id = ? AND k.stand = 'fertig' AND b.title = k.vorher AND k.titel != k.vorher""", (sammlung_id,))
    return {z["buch_id"]: z["titel"] for z in zeilen}
