"""Pflege einer Sammlung (BF-129, sammlungspflege/): die Vorschläge für Band, Titel, Autor und Sprache ansehen und die angehakten
übernehmen."""

from fastapi import APIRouter, Depends, HTTPException

from backend.app.core.auth import braucht
from backend.app.familie.modelle import Profil
from backend.app.models.grenzen import Nr
from backend.app.sammlungspflege import dienst
from backend.app.sammlungspflege.modelle import Pflegeansicht, Uebernehmen, Uebernommen

router = APIRouter(prefix="/api/collections/{collection_id}/pflege", tags=["Sammlungen"])
BEARBEITEN = braucht("bearbeiten")


@router.get("", response_model=Pflegeansicht)
async def ansicht(collection_id: Nr, _: Profil = Depends(BEARBEITEN)) -> Pflegeansicht:
    try:
        return await dienst.ansicht(collection_id)
    except dienst.SammlungFehlt as f:
        raise HTTPException(status_code=404, detail=str(f)) from None


@router.post("", response_model=Uebernommen)
async def uebernehmen(collection_id: Nr, data: Uebernehmen, _: Profil = Depends(BEARBEITEN)) -> Uebernommen:
    try:
        return await dienst.uebernehmen(collection_id, data.ids)
    except dienst.SammlungFehlt as f:
        raise HTTPException(status_code=404, detail=str(f)) from None
