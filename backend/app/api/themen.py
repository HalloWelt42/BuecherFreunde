"""Themen-Sammlungen (BF-153): Vorschläge ansehen, übernehmen, automatisch an- und abschalten."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from backend.app.core import einstellungen
from backend.app.core.auth import braucht
from backend.app.themen import lauf
from backend.app.themen.lauf import Themenstand, themenlauf

router = APIRouter(prefix="/api/themen", tags=["Themen-Sammlungen"], dependencies=[Depends(braucht("bearbeiten"))])


class Uebernommen(BaseModel):
    uebernommen: int
    stand: Themenstand


class Automatisch(BaseModel):
    an: bool


@router.get("", response_model=Themenstand)
async def stand() -> Themenstand:
    return await lauf.themenstand()


@router.post("/uebernehmen", response_model=Uebernommen)
async def uebernehmen() -> Uebernommen:
    """Alle Vorschläge in ihre Sammlungen; danach kommen neue Dokumente gleich hinein (automatisch an)."""
    n = await lauf.uebernehmen()
    await einstellungen.schreiben(lauf.AUTOMATISCH, "1")
    return Uebernommen(uebernommen=n, stand=await lauf.themenstand())


@router.put("/automatisch", response_model=Themenstand)
async def automatisch(a: Automatisch) -> Themenstand:
    await einstellungen.schreiben(lauf.AUTOMATISCH, "1" if a.an else "0")
    return await lauf.themenstand()


@router.post("/ordnen", response_model=Themenstand, dependencies=[Depends(braucht("ki"))])
async def ordnen() -> Themenstand:
    """Den Lauf anstoßen, etwa nach einer neuen Themenliste."""
    await themenlauf.anstossen()
    return await lauf.themenstand()
