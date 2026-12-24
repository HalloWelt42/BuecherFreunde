"""Durchgänge anlegen, lesen, schreiben und weglegen. Ein Durchgang ist ein Blatt zu einer Seite eines Buchs; wer noch einmal übt,
beginnt einen neuen, die früheren bleiben. Gelöscht wird hier nie endgültig: Ein Blatt geht in den Papierkorb (`geloescht_am`)."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape, unescape

import fitz

from backend.app.core.config import settings
from backend.app.core.database import db
from backend.app.eintragungen import aufgaben, blatt
from backend.app.eintragungen.blatt import Blatt, BlattFehler
from backend.app.eintragungen.modelle import BREITE, Buchangabe, Eintragung, Schreibseite, Zettelmarke
from backend.app.services.seiten import buch_seiten
from backend.app.services.storage import get_original_file
from backend.app.texterkennung import ablage as erkennungsablage

SPALTEN = "id, book_id, seite, pfad, inhalt, fassung, striche, angelegt_am, geaendert_am, geloescht_am"
_KOPF = re.compile(r"<kt:kopf>([^<]*)</kt:kopf>")
_VERBOTEN = re.compile(r'[\x00-\x1f\x7f/\\:*?"<>|]+')
_KODIERT = set('%/?#\\"<>`^{}|()')
ORDNERNAME = 80                                 # so viele Zeichen des Titels trägt der Ordner in Klartext


class Fehler(Exception):
    """Warum es nicht geht, in Klartext, mit dem Status der Antwort."""

    def __init__(self, meldung: str, status: int = 409) -> None:
        super().__init__(meldung)
        self.meldung, self.status = meldung, status


def pruefsumme(inhalt: str) -> str:
    return hashlib.sha256(inhalt.encode("utf-8")).hexdigest()[:32]


def umnummeriert(inhalt: str, buch: int) -> str:
    """Das Blatt mit einer anderen Nummer des Buchs im Kopf, sonst Zeichen für Zeichen gleich."""
    def neu(m: re.Match) -> str:
        kopf = json.loads(unescape(m.group(1)))
        kopf["buch"]["buch"] = buch
        return f"<kt:kopf>{escape(json.dumps(kopf, ensure_ascii=False, separators=(',', ':')))}</kt:kopf>"

    return _KOPF.sub(neu, inhalt, count=1)


# -- Adresse in Klartext ------------------------------------------------------------------------------------------------------

def _teil(teil: str) -> str:
    """Ein Pfadteil, wie Klartext ihn in seinen Adressen schreibt: lesbar, Leerzeichen als `_`."""
    aus = "".join("_" if z == " " else "%5F" if z == "_" else quote(z, safe="") if z in _KODIERT or ord(z) < 0x20 else z for z in teil)
    return f"%7E{aus[1:]}" if aus.startswith("~") else aus


def adresse(pfad: str) -> str:
    basis = settings.klartext_url.strip().rstrip("/")
    bereich = settings.klartext_bereich
    return "/".join([basis, _teil(bereich.split(":", 1)[0]), _teil(bereich), *(_teil(t) for t in pfad.split("/"))]) if basis else ""


# -- Lesen --------------------------------------------------------------------------------------------------------------------

def _eintragung(z: dict, nummer: int) -> Eintragung:
    b = blatt.lesen(z["inhalt"])
    marken = [Zettelmarke(kachel=k.id, name=k.name, oben=k.y, x=k.zettel.x, y=k.zettel.y, w=k.zettel.w, h=k.zettel.h)
              for k in b.buch.kacheln if k.zettel and b.auf(k.id)]
    return Eintragung(id=z["id"], buch=z["book_id"], seite=z["seite"], nummer=nummer, pfad=z["pfad"], fassung=z["fassung"], striche=z["striche"],
                      hoehe=b.buch.hoehe, zettel=marken, angelegt_am=z["angelegt_am"], geaendert_am=z["geaendert_am"], adresse=adresse(z["pfad"]))


async def liste(profil_id: str, buch: int) -> list[Eintragung]:
    """Alle Durchgänge des Profils in diesem Buch, je Seite der erste zuerst."""
    zeilen = await db.fetch_all(f"SELECT {SPALTEN} FROM buch_eintragung WHERE profil_id = ? AND book_id = ? AND geloescht_am IS NULL "
                                "ORDER BY seite, angelegt_am, rowid", (profil_id, buch))
    aus: list[Eintragung] = []
    for z in zeilen:
        aus.append(_eintragung(dict(z), sum(e.seite == z["seite"] for e in aus) + 1))
    return aus


async def holen(profil_id: str, nr: str, *, auch_geloescht: bool = False) -> dict:
    z = await db.fetch_one(f"SELECT {SPALTEN} FROM buch_eintragung WHERE id = ? AND profil_id = ?"
                           + ("" if auch_geloescht else " AND geloescht_am IS NULL"), (nr, profil_id))
    if z is None:
        raise Fehler("Diese Eintragung gibt es nicht", 404)
    return dict(z)


async def alle(profil_id: str, geloescht: bool = False) -> list[Schreibseite]:
    """Die Blätter des Profils für Klartext, ohne Inhalt."""
    zeilen = await db.fetch_all(f"SELECT id, pfad, fassung, length(CAST(inhalt AS BLOB)) AS groesse, angelegt_am, geaendert_am, geloescht_am FROM buch_eintragung "
                                f"WHERE profil_id = ? AND geloescht_am IS {'NOT ' if geloescht else ''}NULL ORDER BY pfad", (profil_id,))
    return [Schreibseite(**dict(z)) for z in zeilen]


async def original(buch: int) -> tuple[Path, dict]:
    """Das PDF des Buchs auf dem Gerät (holt es bei Bedarf aus der Kellerwolke) und seine Angaben."""
    z = await db.fetch_one("SELECT id, hash, title, file_format, file_name, page_count FROM books WHERE id = ?", (buch,))
    if z is None:
        raise Fehler("Buch nicht gefunden", 404)
    if z["file_format"] != "pdf":
        raise Fehler("Ausfüllen lassen sich nur Seiten eines PDF")
    pfad = await asyncio.to_thread(get_original_file, z["hash"])
    if pfad is None:
        raise Fehler("Die Datei des Buchs ist gerade nicht zu holen", 503)
    return pfad, dict(z)


# -- Anlegen ------------------------------------------------------------------------------------------------------------------

def _angabe(pfad: Path, buch: dict, seite: int, nr: str) -> Buchangabe:
    with fitz.open(str(pfad)) as doc:
        if not 1 <= seite <= doc.page_count:
            raise Fehler("Diese Seite gibt es im Buch nicht", 404)
        s = doc[seite - 1]
        gedruckt = buch_seiten(buch["hash"], "pdf", buch["page_count"])[1]
        return Buchangabe(buch=buch["id"], titel=buch["title"] or buch["file_name"] or "", seite=seite, durchgang=nr,
                          gedruckt=gedruckt[seite - 1] if seite <= len(gedruckt) else "",
                          hoehe=round(BREITE * s.rect.height / s.rect.width, 2),   # so, wie die Seite im Buch liegt
                          kacheln=aufgaben.kacheln(s, erkennungsablage.lesen(buch["hash"]).get(seite)))


async def _pfad(profil_id: str, b: Buchangabe) -> str:
    """Ordner mit dem Titel, Name mit Seite und Tag; jeder Name nur einmal."""
    vorher = await db.fetch_one("SELECT pfad FROM buch_eintragung WHERE profil_id = ? AND book_id = ? ORDER BY angelegt_am LIMIT 1", (profil_id, b.buch))
    if vorher:
        ordner = vorher["pfad"].split("/")[0]
    else:
        titel = " ".join(_VERBOTEN.sub(" ", b.titel).split())[:ORDNERNAME].strip(" .~") or f"Buch {b.buch}"
        ordner, n = titel, 1
        while await db.fetch_one("SELECT 1 FROM buch_eintragung WHERE profil_id = ? AND substr(pfad, 1, ?) = ?", (profil_id, len(ordner) + 1, f"{ordner}/")):
            n += 1
            ordner = f"{titel} ({n})"
    name = " ".join(_VERBOTEN.sub(" ", f"Seite {b.gedruckt or b.seite} {datetime.now():%Y-%m-%d}").split())
    stamm, n = name, 1
    while await db.fetch_one("SELECT 1 FROM buch_eintragung WHERE profil_id = ? AND pfad = ?", (profil_id, f"{ordner}/{name}{blatt.ENDUNG}")):
        n += 1
        name = f"{stamm} ({n})"
    return f"{ordner}/{name}{blatt.ENDUNG}"


async def beginnen(profil_id: str, buch: int, seite: int, neu: bool) -> Eintragung:
    """Zum Ausfüllen: der jüngste Durchgang der Seite, sonst der erste. Mit `neu` ein weiterer; ist der jüngste noch leer, dieser."""
    da = [e for e in await liste(profil_id, buch) if e.seite == seite]
    if da and (not neu or da[-1].striche == 0):
        return da[-1]
    pfad, angaben = await original(buch)
    nr = str(uuid.uuid4())
    b = await asyncio.to_thread(_angabe, pfad, angaben, seite, nr)
    if da:                                       # derselbe Zuschnitt wie zuletzt, auch von Hand geändert; die Zettel sind leer
        letzter = blatt.lesen((await holen(profil_id, da[-1].id))["inhalt"])
        b.kacheln = [k.model_copy(update={"zettel": None}) for k in letzter.buch.kacheln]
    inhalt = blatt.leer(b)
    await db.execute("INSERT INTO buch_eintragung (id, profil_id, book_id, seite, pfad, inhalt, fassung) VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (nr, profil_id, buch, seite, await _pfad(profil_id, b), inhalt, pruefsumme(inhalt)))
    await db.commit()
    return next(e for e in await liste(profil_id, buch) if e.id == nr)


# -- Schreiben ----------------------------------------------------------------------------------------------------------------

def _pruefen(z: dict, inhalt: str) -> Blatt:
    b = blatt.lesen(inhalt)
    if (b.buch.durchgang, b.buch.buch, b.buch.seite) != (z["id"], z["book_id"], z["seite"]):
        raise BlattFehler("Das Blatt gehört zu einer anderen Buchseite")
    return b


async def schreiben(profil_id: str, nr: str, inhalt: str, erwartet: str) -> str:
    """Eine neue Fassung des Blatts, nur auf die erwartete; antwortet ihre Kennung."""
    z = await holen(profil_id, nr)
    b = await asyncio.to_thread(_pruefen, z, inhalt)
    neu = pruefsumme(inhalt)
    c = await db.execute("UPDATE buch_eintragung SET inhalt = ?, fassung = ?, striche = ?, geaendert_am = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') "
                         "WHERE id = ? AND profil_id = ? AND fassung = ? AND geloescht_am IS NULL", (inhalt, neu, len(b.elemente), nr, profil_id, erwartet))
    if c.rowcount == 0:
        raise Fehler("Das Blatt wurde inzwischen geändert", 412)
    await db.commit()
    return neu


async def weglegen(profil_id: str, nr: str) -> None:
    await holen(profil_id, nr)
    await db.execute("UPDATE buch_eintragung SET geloescht_am = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE id = ? AND profil_id = ?", (nr, profil_id))
    await db.commit()


async def zurueckholen(profil_id: str, nr: str) -> None:
    await holen(profil_id, nr, auch_geloescht=True)
    await db.execute("UPDATE buch_eintragung SET geloescht_am = NULL WHERE id = ? AND profil_id = ?", (nr, profil_id))
    await db.commit()
