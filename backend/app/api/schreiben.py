"""Buchseiten für Klartext (HELF-609): Klartext zeigt die Durchgänge als eigenen Speicher und schreibt die Tinte hierher zurück.

Zugang nur mit dem App-Schlüssel der Kellerwolke einer App aus `SCHREIB_APPS`; sie arbeitet für das erste Profil Verwaltung.

| Weg | Inhalt |
|---|---|
| GET /api/v1/schreiben/blaetter?geloescht= | alle Blätter mit Pfad, Fassung und Größe; mit ETag (304, solange sich nichts ändert) |
| GET /api/v1/schreiben/blaetter/{nr} | ein Blatt; die Fassung steht im ETag |
| PUT /api/v1/schreiben/blaetter/{nr} | neue Fassung auf die in If-Match genannte, sonst 412 |
| DELETE /api/v1/schreiben/blaetter/{nr} | in den Papierkorb |
| POST /api/v1/schreiben/blaetter/{nr}/zurueck | aus dem Papierkorb zurück |
| GET /api/v1/schreiben/seite/{book_id}/{seite}?breite= | die Buchseite als Bild (WebP), in festen Breiten |
| GET /api/v1/schreiben/textstellen?q=&anzahl= | Markierungen des Profils mit Buch, Ort und Weg zur Stelle (HELF-685) |
"""

from __future__ import annotations

import asyncio
import hashlib

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query, Request, Response

from backend.app.core.auth import schreib_app
from backend.app.core.config import settings
from backend.app.eintragungen import dienst, seitenbild
from backend.app.eintragungen.blatt import BlattFehler
from backend.app.eintragungen.modelle import Schreibseite
from backend.app.familie.modelle import Profil
from backend.app.familie.sichtbar import Sicht
from backend.app.models.grenzen import Nr, Seiten
from backend.app.textstellen import suche
from backend.app.textstellen.modelle import Textstelle

router = APIRouter(prefix="/api/v1/schreiben", tags=["Buchseiten beschreiben"])
Kennung = Path(pattern=r"^[0-9a-f-]{36}$")


def _fehler(f: dienst.Fehler) -> HTTPException:
    return HTTPException(f.status, f.meldung)


@router.get("/blaetter", response_model=list[Schreibseite])
async def blaetter(response: Response, geloescht: bool = False, if_none_match: str = Header(""), p: Profil = Depends(schreib_app)):
    liste = await dienst.alle(p.id, geloescht)
    marke = f'"{hashlib.sha256("".join(f"{b.id}{b.pfad}{b.fassung}" for b in liste).encode()).hexdigest()[:24]}"'
    if if_none_match == marke:
        return Response(status_code=304, headers={"ETag": marke})
    response.headers["ETag"] = marke
    return liste


@router.get("/blaetter/{nr}")
async def blatt_lesen(nr: str = Kennung, p: Profil = Depends(schreib_app)) -> Response:
    try:
        z = await dienst.holen(p.id, nr)
    except dienst.Fehler as f:
        raise _fehler(f) from f
    return Response(z["inhalt"], media_type="image/svg+xml", headers={"ETag": f'"{z["fassung"]}"', "Cache-Control": "no-store"})


@router.put("/blaetter/{nr}")
async def blatt_schreiben(request: Request, nr: str = Kennung, if_match: str = Header(""), p: Profil = Depends(schreib_app)) -> dict[str, str]:
    if not if_match:
        raise HTTPException(428, "If-Match mit der gelesenen Fassung fehlt")
    grenze, daten = settings.eintragung_bis_mb * 1024 * 1024, bytearray()
    async for stueck in request.stream():
        daten += stueck
        if len(daten) > grenze:
            raise HTTPException(413, f"Das Blatt ist größer als {settings.eintragung_bis_mb} MB")
    try:
        return {"fassung": await dienst.schreiben(p.id, nr, daten.decode("utf-8"), if_match.strip('"'))}
    except (BlattFehler, UnicodeDecodeError) as f:
        raise HTTPException(422, str(f) if isinstance(f, BlattFehler) else "Das Blatt ist kein Text in UTF-8") from f
    except dienst.Fehler as f:
        raise _fehler(f) from f


@router.delete("/blaetter/{nr}", status_code=204, response_model=None)
async def blatt_weglegen(nr: str = Kennung, p: Profil = Depends(schreib_app)) -> None:
    try:
        await dienst.weglegen(p.id, nr)
    except dienst.Fehler as f:
        raise _fehler(f) from f


@router.post("/blaetter/{nr}/zurueck", status_code=204, response_model=None)
async def blatt_zurueckholen(nr: str = Kennung, p: Profil = Depends(schreib_app)) -> None:
    try:
        await dienst.zurueckholen(p.id, nr)
    except dienst.Fehler as f:
        raise _fehler(f) from f


@router.get("/seite/{book_id}/{seite}")
async def seite(book_id: Nr, seite: Seiten, breite: int = Query(1600, ge=1, le=10_000), if_none_match: str = Header(""),
                p: Profil = Depends(schreib_app)) -> Response:
    """Das Bild ändert sich nie: Ein Buch mit anderer Datei ist ein anderes Buch."""
    breite = seitenbild.breite_waehlen(breite)
    marke = f'"{book_id}-{seite}-{breite}"'
    kopf = {"ETag": marke, "Cache-Control": "private, max-age=31536000, immutable"}
    if if_none_match == marke:
        return Response(status_code=304, headers=kopf)
    try:
        pfad, _angaben = await dienst.original(book_id)
        daten = await asyncio.to_thread(seitenbild.bild, pfad, seite, breite)
    except dienst.Fehler as f:
        raise _fehler(f) from f
    except IndexError as f:
        raise HTTPException(404, "Diese Seite gibt es im Buch nicht") from f
    return Response(daten, media_type="image/webp", headers=kopf)


@router.get("/textstellen", response_model=list[Textstelle])
async def textstellen(q: str = Query("", max_length=200), anzahl: int = Query(50, ge=1, le=200), p: Profil = Depends(schreib_app)) -> list[Textstelle]:
    """Zum Einfügen in eine Seite: die passenden Markierungen, die jüngste zuerst; ohne Suchwort die jüngsten."""
    return await suche.suchen(q, p.id, Sicht.von(p), anzahl)
