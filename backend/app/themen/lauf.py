"""Der Auftrag "Computertechnik ordnen" (BF-153): jeder Kandidat (regeln.kandidaten_sql) bekommt einmal je Fassung der
Themenliste ein Urteil in `thema_urteil`. Erst die ISBN im ganzen Text (dann ist es ein Buch, kein Thema), sonst fragt die KI
gebündelt. Ein Urteil ist ein Vorschlag; übernommen wird auf Wunsch (uebernehmen) und danach, solange "automatisch" an ist,
gleich beim Urteil. So kommen neue Dokumente nach dem Hinzufügen von selbst in ihre Sammlung."""

from __future__ import annotations

import asyncio
import logging

from pydantic import BaseModel

from backend.app.core import einstellungen
from backend.app.core.config import settings
from backend.app.core.database import db
from backend.app.einrichtung.auftrag import Auftrag, Ruhen
from backend.app.einrichtung.modelle import Teil
from backend.app.services import sammlungen
from backend.app.services.ki import KiFehler, ki
from backend.app.services.storage import load_fulltext
from backend.app.themen import regeln
from backend.app.themen.regeln import Themenliste, Werk, themenliste

logger = logging.getLogger("buecherfreunde.themen")
AUTOMATISCH = "themen_automatisch"           # app_settings: "1" Urteile gleich übernehmen
FARBE = "#0f766e"
TOKEN_JE_WERK = 20


async def automatisch() -> bool:
    return await einstellungen.lesen(AUTOMATISCH) == "1"


def _offen(liste: Themenliste) -> tuple[str, tuple]:
    wo, werte = regeln.kandidaten_sql(liste)
    return f"{wo} AND NOT EXISTS (SELECT 1 FROM thema_urteil u WHERE u.buch_id = b.id AND u.fassung = ?)", (*werte, liste.fassung)


async def _urteilen(nr: int, thema: str, grund: str, stand: str, fassung: str) -> None:
    await db.execute("""INSERT INTO thema_urteil (buch_id, thema, grund, stand, fassung) VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(buch_id) DO UPDATE SET thema = excluded.thema, grund = excluded.grund, stand = excluded.stand,
                        fassung = excluded.fassung, am = excluded.am""", (nr, thema, grund, stand, fassung))


async def _sammlung(name: str) -> int:
    z = await db.fetch_one("SELECT id FROM collections WHERE name = ?", (name,))
    return z["id"] if z else await sammlungen.anlegen(name, FARBE)


async def uebernehmen(buecher: list[int] | None = None) -> int:
    """Die Vorschläge (alle oder diese Bücher) in ihre Sammlungen; nur Bücher, die noch in keiner sind. Gibt die Zahl zurück."""
    liste = themenliste()
    wo = "u.stand = 'vorschlag' AND u.thema != ''" + (f" AND u.buch_id IN ({','.join('?' * len(buecher))})" if buecher else "")
    zeilen = await db.fetch_all(f"SELECT u.buch_id, u.thema FROM thema_urteil u JOIN books b ON b.id = u.buch_id WHERE {wo} AND b.sammlung_id IS NULL",
                                tuple(buecher or ()))
    ids: dict[str, int] = {}
    async with db.einheit():
        for z in zeilen:
            thema = liste.thema(z["thema"])
            if thema is None:
                continue
            if thema.schluessel not in ids:
                ids[thema.schluessel] = await _sammlung(liste.sammlungsname(thema))
            await db.execute("UPDATE books SET sammlung_id = ? WHERE id = ? AND sammlung_id IS NULL", (ids[thema.schluessel], z["buch_id"]))
            await db.execute("UPDATE thema_urteil SET stand = 'uebernommen' WHERE buch_id = ?", (z["buch_id"],))
    if zeilen:
        logger.info("%d Dokumente in %d Sammlungen von %s", len(zeilen), len(ids), liste.kategorie)
    return len(zeilen)


class Beispiel(BaseModel):
    id: int
    title: str


class Themenzahl(BaseModel):
    schluessel: str
    name: str
    sammlung: str                               # so heißt ihre Sammlung
    vorgeschlagen: int
    uebernommen: int
    beispiele: list[Beispiel]


class Themenstand(BaseModel):
    kategorie: str
    automatisch: bool
    offen: int                                  # Kandidaten ohne Urteil
    keins: int                                  # kein Fachtext zu Computern
    mit_isbn: int                               # ISBN im Text: ein Buch
    ohne_antwort: int                           # die KI sagte nichts Brauchbares
    themen: list[Themenzahl]


BEISPIELE = 6


async def themenstand() -> Themenstand:
    liste = themenliste()
    wo, werte = _offen(liste)
    offen = (await db.fetch_one(f"SELECT COUNT(*) AS n FROM books b WHERE {wo}", werte))["n"]
    zahlen = {(z["thema"], z["stand"], z["isbn"]): z["n"] for z in await db.fetch_all(
        """SELECT u.thema, CASE WHEN u.stand = 'vorschlag' AND u.thema != '' AND b.sammlung_id IS NOT NULL THEN 'anderswo' ELSE u.stand END AS stand,
                  u.grund LIKE 'ISBN%' AS isbn, COUNT(*) AS n FROM thema_urteil u JOIN books b ON b.id = u.buch_id
           WHERE u.fassung = ? GROUP BY 1, 2, 3""", (liste.fassung,))}      # schon in einer anderen Sammlung: kein offener Vorschlag
    themen = []
    for t in liste.themen:
        beispiele = await db.fetch_all("""SELECT b.id, b.title FROM thema_urteil u JOIN books b ON b.id = u.buch_id
                                          WHERE u.thema = ? AND u.fassung = ? ORDER BY b.page_count DESC LIMIT ?""", (t.schluessel, liste.fassung, BEISPIELE))
        themen.append(Themenzahl(schluessel=t.schluessel, name=t.name, sammlung=liste.sammlungsname(t),
                                 vorgeschlagen=zahlen.get((t.schluessel, "vorschlag", 0), 0), uebernommen=zahlen.get((t.schluessel, "uebernommen", 0), 0),
                                 beispiele=[Beispiel(**b) for b in beispiele]))
    return Themenstand(kategorie=liste.kategorie, automatisch=await automatisch(), offen=offen,
                       keins=zahlen.get(("", "vorschlag", 0), 0), mit_isbn=zahlen.get(("", "vorschlag", 1), 0),
                       ohne_antwort=sum(n for (_, s, _), n in zahlen.items() if s == "fehler"), themen=themen)


class Themenlauf(Auftrag):
    art = "themen"
    was = f"{themenliste().kategorie} ordnen"

    def __init__(self) -> None:
        super().__init__()
        self._anstoss = asyncio.Lock()

    def abstand_s(self) -> float:
        return 0

    async def _offen_zahl(self) -> int:
        wo, werte = _offen(themenliste())
        return (await db.fetch_one(f"SELECT COUNT(*) AS n FROM books b WHERE {wo}", werte))["n"]

    async def zaehlen(self) -> tuple[int, int, list[Teil]]:
        liste = themenliste()
        gesehen = (await db.fetch_one("SELECT COUNT(*) AS n FROM thema_urteil WHERE fassung = ?", (liste.fassung,)))["n"]
        thema = (await db.fetch_one("SELECT COUNT(*) AS n FROM thema_urteil WHERE fassung = ? AND thema != ''", (liste.fassung,)))["n"]
        gesamt = gesehen + await self._offen_zahl()
        return gesamt, gesehen, [Teil(schluessel="fertig", name="Gesehen", gesamt=gesamt, fertig=gesehen),
                                 Teil(schluessel="thema", name="Mit Thema", gesamt=gesamt, fertig=thema)]

    async def anstossen(self) -> None:
        """Nach dem Hinzufügen und beim Start: läuft nichts und ist etwas offen, ein neuer Lauf (nicht nach Anhalten von Hand)."""
        async with self._anstoss:
            if self.laeuft or not ki.bereit:
                return
            z = await self.zeile()
            if z is not None and z["stand"] == "pause":
                return
            if await self._offen_zahl():
                await self.beginnen()

    async def naechstes(self) -> bool:
        liste = themenliste()
        wo, werte = _offen(liste)
        zeilen = await db.fetch_all(f"SELECT b.id, b.hash, b.title, b.author, b.file_name, b.page_count, b.umschlag_schlicht FROM books b "
                                    f"WHERE {wo} ORDER BY b.id LIMIT ?", (*werte, settings.themen_je_anfrage))
        if not zeilen:
            return False
        werke, texte = [], []
        for z in zeilen:
            text = await asyncio.to_thread(load_fulltext, z["hash"]) or ""
            if isbn := await asyncio.to_thread(regeln.isbn_im_text, text, z["page_count"]):
                await _urteilen(z["id"], "", f"ISBN {isbn} im Text", "vorschlag", liste.fassung)
                continue
            werke.append(Werk(**z))
            texte.append(text)
        if werke:
            await self._fragen(liste, werke, texte)
        await db.commit()
        return True

    async def _fragen(self, liste: Themenliste, werke: list[Werk], texte: list[str]) -> None:
        titel = f"Themen: {len(werke)} Werke ab {werke[0].title[:60]}"
        try:
            roh = await ki.json_antwort(regeln.system(liste), regeln.anfrage(werke, texte), "themen", regeln.schema(liste, len(werke)),
                                        titel=titel, prioritaet="hintergrund", geduld=True, temperature=0.1,
                                        max_tokens=TOKEN_JE_WERK * len(werke) + 200)
        except KiFehler as f:
            if f.art != "einzeln":
                raise Ruhen(f"Die KI antwortet gerade nicht: {f}") from f
            roh = None
        urteile = regeln.antwort_lesen(roh, werke, liste)
        sofort = await automatisch()
        for w in werke:
            if w.id in urteile:
                await _urteilen(w.id, urteile[w.id], "", "vorschlag", liste.fassung)
            else:
                await _urteilen(w.id, "", "Die KI sagte dazu nichts Brauchbares", "fehler", liste.fassung)
        await db.commit()
        if sofort:
            await uebernehmen([i for i, t in urteile.items() if t])


themenlauf = Themenlauf()
