"""Pflege einer Sammlung (BF-129, sammlungspflege/): die Vorschläge für Band, Titel, Autor und Sprache ansehen und die angehakten
übernehmen; das Wiki der Reihe eintragen und abgleichen."""

from fastapi import APIRouter, Depends, HTTPException

from backend.app.core.auth import braucht
from backend.app.familie.modelle import Profil
from backend.app.models.grenzen import Nr
from backend.app.sammlungspflege import dienst, kititel, wikiabgleich
from backend.app.sammlungspflege.modelle import Pflegeansicht, Uebernehmen, Uebernommen
from backend.app.sammlungspflege.wikiabgleich import Wikieinstellung, Wikistand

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


# -- Wiki der Reihe (sammlungspflege/wikiabgleich.py) ------------------------------------------------------------------------

async def _da(collection_id: int) -> None:
    if not await dienst.gibt_es(collection_id):
        raise HTTPException(status_code=404, detail="Sammlung nicht gefunden")


@router.get("/wiki", response_model=Wikistand)
async def wiki_lesen(collection_id: Nr, _: Profil = Depends(BEARBEITEN)) -> Wikistand:
    await _da(collection_id)
    return await wikiabgleich.stand(collection_id)


@router.put("/wiki", response_model=Wikistand)
async def wiki_einstellen(collection_id: Nr, data: Wikieinstellung | None = None, _: Profil = Depends(BEARBEITEN)) -> Wikistand:
    """Ohne Angaben ist das Wiki der Sammlung vergessen, samt dem, was es wusste."""
    await _da(collection_id)
    await wikiabgleich.einstellen(collection_id, data)
    return await wikiabgleich.stand(collection_id)


@router.post("/wiki/abgleichen", response_model=Wikistand)
async def wiki_abgleichen(collection_id: Nr, _: Profil = Depends(BEARBEITEN)) -> Wikistand:
    await _da(collection_id)
    try:
        return await wikiabgleich.wikiabgleich.abgleichen(collection_id)
    except wikiabgleich.KeineBaende as f:
        raise HTTPException(status_code=409, detail=str(f)) from None


# -- Titel mit der KI glätten (sammlungspflege/kititel.py) -------------------------------------------------------------------

@router.get("/ki", response_model=kititel.Kistand)
async def ki_lesen(collection_id: Nr, _: Profil = Depends(BEARBEITEN)) -> kititel.Kistand:
    await _da(collection_id)
    return await kititel.stand(collection_id)


@router.post("/ki/glaetten", response_model=kititel.Kistand)
async def ki_glaetten(collection_id: Nr, _: Profil = Depends(braucht("ki")), __: Profil = Depends(BEARBEITEN)) -> kititel.Kistand:
    await _da(collection_id)
    await kititel.kititel.glaetten(collection_id)
    return await kititel.stand(collection_id)
