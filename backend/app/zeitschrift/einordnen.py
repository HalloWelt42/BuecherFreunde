"""Hefte in ihre Zeitschrift (BF-131): jedes Buch ohne Sammlung, dessen Name ein Heft nennt, kommt in die Zeitschrift
dieses Namens, mit Jahrgang, Nummer und Sonderheft. Gibt es die Zeitschrift noch nicht, legt die App sie an, sobald
mindestens `NEU_AB` Hefte sie nennen; ein einzelnes Heft bleibt, wo es ist, bis ein zweites kommt oder es jemand
zuordnet. Läuft beim Start über den Bestand und nach jedem neuen Buch; Bücher in einer Sammlung bleiben unberührt."""

from __future__ import annotations

import logging
from collections import Counter, defaultdict

from backend.app.core.database import db
from backend.app.services.sammlungsfinder import normiert
from backend.app.zeitschrift.erkennen import Heft, heft

logger = logging.getLogger("buecherfreunde.zeitschrift")
NEU_AB = 2                    # so viele Hefte eines Namens legen eine neue Zeitschrift an
FARBE = "#0e7490"
GATTUNGSWOERTER = ("magazine", "magazin", "zeitschrift")


def schluessel(name: str) -> str:
    """Gleich geschrieben im Sinn der Zeitschrift: "Spielheft Technik" und "SpielheftTechnik" sind eine, "f't Magazin" und
    "Ft" auch (ein Gattungswort am Ende zählt nicht)."""
    woerter = name.split()
    if len(woerter) > 1 and normiert(woerter[-1]) in GATTUNGSWOERTER:
        woerter = woerter[:-1]
    return normiert(" ".join(woerter)).replace(" ", "")


def hefttitel(zeitschrift: str, jahr: int, nr: int | None, sonderheft: bool, thema: str = "") -> str:
    """Der einheitliche Titel eines Hefts: "Testheft 03/2007", "f't Magazin Sonderheft (Basteln) 02/2025"."""
    sonder = f" Sonderheft ({thema})" if sonderheft and thema else " Sonderheft" if sonderheft else ""
    return f"{zeitschrift}{sonder} {nr:02d}/{jahr}" if nr else f"{zeitschrift}{sonder} {jahr}"


async def titel_angleichen() -> int:
    """Jedes Heft einer Zeitschrift, das nicht von Hand bearbeitet ist, trägt den einheitlichen Titel; das Thema eines
    Sonderhefts kommt aus dem bisherigen Titel. Liefert, wie viele Titel sich geändert haben."""
    n = 0
    for b in await db.fetch_all("""SELECT b.id, b.title, b.file_name, b.ausgabe_jahr, b.ausgabe_nr, b.sonderheft, c.name FROM books b
                                   JOIN collections c ON c.id = b.sammlung_id
                                   WHERE c.art = 'zeitschrift' AND b.ausgabe_jahr IS NOT NULL AND COALESCE(b.manuell_bearbeitet, 0) = 0"""):
        h = heft(b["title"], b["file_name"])
        neu = hefttitel(b["name"], b["ausgabe_jahr"], b["ausgabe_nr"], bool(b["sonderheft"]), h.thema if h else "")
        if neu != b["title"]:
            await db.execute("UPDATE books SET title = ? WHERE id = ?", (neu, b["id"]))
            n += 1
    if n:
        from backend.app.ablage.umbenennen import umbenennen
        await umbenennen.anstossen()                      # die Dateinamen in der Kellerwolke folgen dem Titel
    return n


async def einordnen() -> int:
    """Ordnet alle erkannten Hefte ohne Sammlung ein; liefert, wie viele."""
    gruppen: dict[str, list[tuple[int, Heft]]] = defaultdict(list)
    for b in await db.fetch_all("SELECT id, title, file_name FROM books WHERE sammlung_id IS NULL"):
        if h := heft(b["title"], b["file_name"]):
            gruppen[schluessel(h.zeitschrift)].append((b["id"], h))
    if not gruppen:
        await titel_angleichen()
        return 0
    da = {schluessel(z["name"]): z["id"] for z in await db.fetch_all("SELECT id, name FROM collections WHERE art = 'zeitschrift'")}
    gesamt = 0
    async with db.einheit():
        for k, hefte in gruppen.items():
            sammlung = da.get(k)
            if sammlung is None:
                if len(hefte) < NEU_AB:
                    continue
                name = Counter(h.zeitschrift for _, h in hefte).most_common(1)[0][0]
                c = await db.execute("INSERT INTO collections (name, description, color, art) VALUES (?, '', ?, 'zeitschrift')", (name, FARBE))
                sammlung = da[k] = c.lastrowid
                logger.info("Zeitschrift %s angelegt (%d Hefte)", name, len(hefte))
            for buch, h in hefte:
                await db.execute("UPDATE books SET sammlung_id = ?, ausgabe_jahr = ?, ausgabe_nr = ?, sonderheft = ? WHERE id = ?",
                                 (sammlung, h.ausgabe.jahr, h.ausgabe.nr, int(h.ausgabe.sonderheft), buch))
            gesamt += len(hefte)
    await titel_angleichen()
    return gesamt
