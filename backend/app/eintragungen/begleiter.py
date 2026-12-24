"""Die ausgefüllten Seiten eines Buchs als eigener Begleiter neben seinem Original in der Kellerwolke (Rolle `eintragungen`), damit
ein Neuaufbau sie zurückholt. Eigen, weil ein Blatt mit seinen Rohdaten Hunderte Kilobyte groß wird; der Begleiter `persoenlich`
bleibt so klein, wie er beim Lesen sein muss. Geschrieben vom Auftrag "Persönliches nachführen" (einrichtung/nachfuehren.py).

Form `buecherfreunde-eintragungen/1`: `{art, buch, hash, profile: {<profil_id>: [Blattzeile]}}`, auch mit Blättern im Papierkorb."""

from __future__ import annotations

from pydantic import BaseModel, Field

from backend.app.ablage.wolke import wolke
from backend.app.core.database import db

FORM = "buecherfreunde-eintragungen/1"
ROLLE = "eintragungen"
ZUSATZ = ".eintragungen.json"


class Blattzeile(BaseModel):
    """Eine Zeile in buch_eintragung, ohne Profil und Buch."""
    id: str
    seite: int
    pfad: str
    inhalt: str
    fassung: str
    striche: int = 0
    angelegt_am: str
    geaendert_am: str
    geloescht_am: str | None = None


class Begleiter(BaseModel):
    art: str = FORM
    buch: int
    hash: str
    profile: dict[str, list[Blattzeile]] = Field(default_factory=dict)


async def knoten(original: str) -> str | None:
    b = next((b for b in await wolke.begleiter(original) if b.get("rolle") == ROLLE), None)
    return b["id"] if b else None


async def schreiben(original: str, buch: int, file_hash: str) -> int:
    """Schreibt den Begleiter neu; ohne Blätter und ohne Begleiter bleibt es dabei. Antwortet die Größe in Byte."""
    je: dict[str, list[Blattzeile]] = {}
    for z in await db.fetch_all("SELECT * FROM buch_eintragung WHERE book_id = ? ORDER BY seite, angelegt_am, id", (buch,)):
        je.setdefault(z["profil_id"], []).append(Blattzeile(**{k: v for k, v in dict(z).items() if k in Blattzeile.model_fields}))
    if not je and await knoten(original) is None:
        return 0
    inhalt = Begleiter(buch=buch, hash=file_hash, profile=je).model_dump_json(exclude_none=True).encode("utf-8")
    await wolke.begleiter_setzen(original, ROLLE, ZUSATZ, inhalt, "application/json")
    return len(inhalt)


def lesen(inhalt: bytes) -> Begleiter:
    return Begleiter.model_validate_json(inhalt)


async def einspielen(buch: int, b: Begleiter, abbildung: dict[str, str]) -> bool:
    """Nach einem Neuaufbau: die Blätter der Profile, die es gibt. Das Buch bekommt eine neue Nummer, der Kopf der Blätter auch."""
    from backend.app.eintragungen import dienst

    da = False
    for kennung, zeilen in b.profile.items():
        pid = abbildung.get(kennung, kennung)
        if not await db.fetch_one("SELECT 1 FROM profil WHERE id = ?", (pid,)):
            continue
        for z in zeilen:
            inhalt = dienst.umnummeriert(z.inhalt, buch)
            await db.execute("INSERT OR IGNORE INTO buch_eintragung(id, profil_id, book_id, seite, pfad, inhalt, fassung, striche, angelegt_am, "
                             "geaendert_am, geloescht_am) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                             (z.id, pid, buch, z.seite, z.pfad, inhalt, dienst.pruefsumme(inhalt), z.striche, z.angelegt_am, z.geaendert_am,
                              z.geloescht_am))
            da = True
    return da
