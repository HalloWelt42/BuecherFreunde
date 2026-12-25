"""Textstellen in Klartext übernehmen (HELF-685), für den Leser: ob es geht, welche Seite, und das Zitat anhängen. Klartext sucht
umgekehrt über `api/schreiben.py` in den Markierungen."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from backend.app.api import vorhanden
from backend.app.core.auth import braucht
from backend.app.core.database import db
from backend.app.familie.modelle import Profil
from backend.app.models.grenzen import Nr
from backend.app.textstellen import uebernehmen
from backend.app.textstellen.klartext import KlartextFehler
from backend.app.textstellen.modelle import Seitenwahl, Uebernahme, Uebernommen

router = APIRouter(prefix="/api", tags=["Textstellen"])
MARKIERUNGEN = braucht("markierungen")


class Stand(BaseModel):
    bereit: bool                                 # dieses Profil kann Textstellen übernehmen


async def _darf(p: Profil = Depends(MARKIERUNGEN)) -> Profil:
    if not await uebernehmen.darf(p):
        raise HTTPException(409, "Textstellen übernimmt nur das Profil, dem das Konto gehört, und nur mit angeschlossenem Klartext")
    return p


async def _titel(buch: int) -> str:
    await vorhanden.buch(buch)
    z = await db.fetch_one("SELECT title, file_name FROM books WHERE id = ?", (buch,))
    return (z["title"] or z["file_name"] or "") if z else ""


def _basis(request: Request) -> str:
    """Die Adresse, unter der jemand BücherFreunde gerade benutzt: Dorthin führt der Link im Zitat zurück."""
    herkunft = request.headers.get("origin", "")
    return herkunft if herkunft.startswith(("https://", "http://")) else str(request.base_url)


@router.get("/textstellen/stand", response_model=Stand)
async def stand(p: Profil = Depends(MARKIERUNGEN)) -> Stand:
    return Stand(bereit=await uebernehmen.darf(p))


@router.get("/books/{book_id}/textstellen/seiten", response_model=Seitenwahl)
async def seiten(book_id: Nr, q: str = Query("", max_length=200), p: Profil = Depends(_darf)) -> Seitenwahl:
    try:
        return await uebernehmen.auswahl(p, q, await _titel(book_id))
    except KlartextFehler as f:
        raise HTTPException(503, f.meldung) from f


@router.post("/books/{book_id}/textstellen", response_model=Uebernommen)
async def textstelle_uebernehmen(book_id: Nr, daten: Uebernahme, request: Request, p: Profil = Depends(_darf)) -> Uebernommen:
    try:
        return await uebernehmen.uebernehmen(p, book_id, await _titel(book_id), daten, _basis(request))
    except KlartextFehler as f:
        raise HTTPException(404 if f.antwort == 404 else 503, f.meldung) from f
