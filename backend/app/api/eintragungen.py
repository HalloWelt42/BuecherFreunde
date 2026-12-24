"""Eintragungen in Buchseiten für den Leser (HELF-609): auflisten, zum Ausfüllen öffnen, als Ebene zeigen, als PDF ausgeben. Die
Tinte selbst kommt aus Klartext (`api/schreiben.py`)."""

from __future__ import annotations

import asyncio
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Path, Response
from pydantic import BaseModel

from backend.app.api import vorhanden
from backend.app.core.auth import braucht
from backend.app.core.config import settings
from backend.app.eintragungen import ausgabe, blatt, dienst
from backend.app.eintragungen.modelle import Eintragung
from backend.app.familie import profile
from backend.app.familie.modelle import Profil
from backend.app.models.grenzen import Nr, Seiten

router = APIRouter(prefix="/api/books/{book_id}/eintragungen", tags=["Eintragungen"])
MARKIERUNGEN = braucht("markierungen")
INHALT = braucht("markierungen", inhalt=True)
Kennung = Path(pattern=r"^[0-9a-f-]{36}$")
BILDKOPF = {"Cache-Control": "private, max-age=31536000, immutable", "Content-Security-Policy": "default-src 'none'",
            "X-Content-Type-Options": "nosniff"}


class Buchstand(BaseModel):
    ausfuellen: bool                             # dieses Profil kann hier Seiten ausfüllen (Klartext ist angeschlossen)
    eintragungen: list[Eintragung]


class Beginn(BaseModel):
    seite: Seiten
    neu: bool = False                            # ein weiterer Durchgang


async def _darf_ausfuellen(p: Profil) -> bool:
    """Klartext arbeitet für das Konto, also für sein erstes Profil Verwaltung; andere Profile sehen nur ihre Eintragungen."""
    return bool(settings.klartext_url.strip()) and (await profile.erste_verwaltung()).id == p.id


def _fehler(f: dienst.Fehler) -> HTTPException:
    return HTTPException(f.status, f.meldung)


async def _zeile(p: Profil, buch: int, nr: str) -> dict:
    try:
        z = await dienst.holen(p.id, nr)
    except dienst.Fehler as f:
        raise _fehler(f) from f
    if z["book_id"] != buch:
        raise HTTPException(404, "Diese Eintragung gibt es nicht")
    return z


@router.get("", response_model=Buchstand)
async def eintragungen(book_id: Nr, p: Profil = Depends(MARKIERUNGEN)) -> Buchstand:
    await vorhanden.buch(book_id)
    return Buchstand(ausfuellen=await _darf_ausfuellen(p), eintragungen=await dienst.liste(p.id, book_id))


@router.post("", response_model=Eintragung)
async def ausfuellen(book_id: Nr, data: Beginn, p: Profil = Depends(MARKIERUNGEN)) -> Eintragung:
    """Der Durchgang, in dem es weitergeht, mit seiner Adresse in Klartext; der erste entsteht dabei, mit `neu` ein weiterer."""
    if not await _darf_ausfuellen(p):
        raise HTTPException(409, "Zum Ausfüllen fehlt Klartext" if not settings.klartext_url.strip() else "Ausfüllen kann nur das Profil, dem das Konto gehört")
    try:
        return await dienst.beginnen(p.id, book_id, data.seite, data.neu)
    except dienst.Fehler as f:
        raise _fehler(f) from f


@router.get("/{nr}/ebene.svg")
async def ebene(book_id: Nr, nr: str = Kennung, p: Profil = Depends(INHALT)) -> Response:
    """Die Tinte auf der Seite, durchsichtig. Die Adresse trägt die Fassung (`?v=`), darum darf der Browser sie behalten."""
    z = await _zeile(p, book_id, nr)
    b = await asyncio.to_thread(blatt.lesen, z["inhalt"])
    return Response(b.ebene(), media_type="image/svg+xml", headers=BILDKOPF)


@router.get("/{nr}/zettel/{kachel}.svg")
async def zettel(book_id: Nr, kachel: str = Path(max_length=60), nr: str = Kennung, p: Profil = Depends(INHALT)) -> Response:
    z = await _zeile(p, book_id, nr)
    b = await asyncio.to_thread(blatt.lesen, z["inhalt"])
    k = next((k for k in b.buch.kacheln if k.id == kachel and k.zettel), None)
    if k is None or k.zettel is None:
        raise HTTPException(404, "Diesen Zettel gibt es nicht")
    return Response(b.zettel(k), media_type="image/svg+xml", headers=BILDKOPF)


@router.get("/{nr}/seite.pdf")
async def seite_pdf(book_id: Nr, nr: str = Kennung, p: Profil = Depends(INHALT)) -> Response:
    """Die Seite mit ihren Eintragungen als PDF, die Zettel dahinter."""
    z = await _zeile(p, book_id, nr)
    try:
        original, _angaben = await dienst.original(book_id)
    except dienst.Fehler as f:
        raise _fehler(f) from f
    daten = await asyncio.to_thread(lambda: ausgabe.pdf(original, blatt.lesen(z["inhalt"])))
    name = z["pfad"].replace("/", " ").removesuffix(blatt.ENDUNG) + ".pdf"
    return Response(daten, media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})
