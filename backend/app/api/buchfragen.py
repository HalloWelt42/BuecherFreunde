"""Fragen an ein Buch (BF-151): stellen, lesen, löschen; je Profil, nur mit der Fähigkeit KI."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path

from backend.app.api import vorhanden
from backend.app.buchfragen import dienst
from backend.app.buchfragen.modelle import Buchfrage, FrageNeu
from backend.app.core.auth import braucht
from backend.app.familie.modelle import Profil
from backend.app.models.grenzen import Nr

router = APIRouter(prefix="/api/books", tags=["Fragen an ein Buch"])
KI = braucht("ki")
FEHLT = "Frage nicht gefunden"
Kennung = Path(pattern=r"^[0-9a-f-]{36}$")


@router.get("/{book_id}/fragen", response_model=list[Buchfrage])
async def fragen(book_id: Nr, p: Profil = Depends(KI)) -> list[Buchfrage]:
    """Die Fragen des Profils an das Buch, die neueste zuerst; eine laufende hat Stand `laeuft`."""
    await vorhanden.buch(book_id)
    return await dienst.liste(p.id, book_id)


@router.post("/{book_id}/fragen", response_model=Buchfrage, status_code=202)
async def frage_stellen(book_id: Nr, data: FrageNeu, p: Profil = Depends(KI)) -> Buchfrage:
    """Stellt die Frage; die Antwort kommt im Hintergrund, die Liste zeigt sie, sobald sie da ist."""
    await vorhanden.buch(book_id)
    return await dienst.stellen(p.id, book_id, data.frage)


@router.delete("/{book_id}/fragen/{frage_id}", status_code=204, response_model=None)
async def frage_loeschen(book_id: Nr, frage_id: str = Kennung, p: Profil = Depends(KI)) -> None:
    if not await dienst.loeschen(p.id, book_id, frage_id):
        raise HTTPException(status_code=404, detail=FEHLT)
