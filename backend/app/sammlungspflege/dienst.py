"""Pflege einer Sammlung (BF-129): die Vorschläge zeigen und die angehakten übernehmen.

Übernommen wird, was die Vorschläge in diesem Augenblick sagen, nie was der Browser schickt: die Liste der Nummern wählt nur
aus. Ein Buch, das nicht dazugehört, verlässt die Sammlung ohne Band und bleibt sonst, wie es ist. Ein geändertes Buch gilt als
von Hand bearbeitet (der Nutzer hat jede Änderung gesehen), seine Autoren werden neu verknüpft, den Suchindex zieht die
Datenbank selbst nach."""

from __future__ import annotations

import asyncio

from backend.app.ablage.umbenennen import umbenennen
from backend.app.annahme.eintragen import autoren_verknuepfen
from backend.app.core.database import db
from backend.app.sammlungspflege import kititel, regeln, wikiabgleich
from backend.app.sammlungspflege.modelle import SPALTE, Buchstand, Buchvorschlag, Pflegeansicht, Uebernommen


class SammlungFehlt(LookupError):
    pass


async def gibt_es(sammlung_id: int) -> bool:
    return await db.fetch_one("SELECT 1 AS da FROM collections WHERE id = ?", (sammlung_id,)) is not None


async def _sammlung(sammlung_id: int) -> tuple[str, list[Buchstand]]:
    s = await db.fetch_one("SELECT name FROM collections WHERE id = ?", (sammlung_id,))
    if s is None:
        raise SammlungFehlt("Sammlung nicht gefunden")
    zeilen = await db.fetch_all("""SELECT id, title, author, file_name, band_nummer, language FROM books WHERE sammlung_id = ?
                                   ORDER BY id""", (sammlung_id,))
    return s["name"], [Buchstand(id=z["id"], titel=z["title"] or "", autor=z["author"] or "", dateiname=z["file_name"] or "",
                                 band=z["band_nummer"] or "", sprache=z["language"] or "") for z in zeilen]


async def vorschlaege(sammlung_id: int) -> tuple[Pflegeansicht, list[Buchvorschlag]]:
    name, buecher = await _sammlung(sammlung_id)
    alle = regeln.vorschlaege(name, buecher, await wikiabgleich.quellbaende(sammlung_id), await kititel.vorschlaege(sammlung_id))
    return Pflegeansicht(sammlung_id=sammlung_id, name=name, buecher=len(buecher), vorschlaege=alle), alle


async def ansicht(sammlung_id: int) -> Pflegeansicht:
    return (await vorschlaege(sammlung_id))[0]


async def uebernehmen(sammlung_id: int, ids: list[int]) -> Uebernommen:
    _, alle = await vorschlaege(sammlung_id)
    gewaehlt = [v for v in alle if v.buch_id in set(ids)]
    geaendert = heraus = 0
    async with db.einheit():
        for v in gewaehlt:
            if v.heraus:
                await db.execute("UPDATE books SET sammlung_id = NULL, band_nummer = '' WHERE id = ? AND sammlung_id = ?", (v.buch_id, sammlung_id))
                heraus += 1
            elif v.aenderungen:
                felder = {SPALTE[a.feld]: a.neu for a in v.aenderungen}
                zuweisungen = ", ".join(f"{k} = ?" for k in felder)
                await db.execute(f"UPDATE books SET {zuweisungen}, manuell_bearbeitet = 1, updated_at = datetime('now') WHERE id = ?",
                                 (*felder.values(), v.buch_id))
                if "author" in felder:
                    await autoren_verknuepfen(v.buch_id, felder["author"])
                geaendert += 1
    if geaendert:
        asyncio.create_task(umbenennen.anstossen())    # Namen der Dateien in der Kellerwolke folgen Titel und Autor
    return Uebernommen(geaendert=geaendert, herausgenommen=heraus)
