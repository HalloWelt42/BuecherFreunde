"""Helfer beim Lesen: Nachschlagen und das Gespräch über ein Buch, beide als kleines Fenster in der App."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse

from backend.app.core.auth import KOPF, braucht, sicht, verify_token, verify_token_inhalt
from backend.app.familie import sichtbar
from backend.app.familie.sichtbar import Sicht
from backend.app.services import gespraech, nachschlagen
from backend.app.services.hausdienst import DienstFehler
from backend.app.services.ki import ki

router = APIRouter(prefix="/api", tags=["Helfer"])


def _http(f: DienstFehler) -> HTTPException:
    return HTTPException(f.status, f.meldung)


def _sitzung(request: Request) -> str:
    return request.headers.get(KOPF, "")


@router.get("/nachschlag/suche", response_model=list[nachschlagen.Nachschlagtreffer], dependencies=[Depends(braucht("nachschlagen"))])
async def nachschlag_suche(request: Request, q: str = Query(min_length=1, max_length=400), nur_titel: bool = False, _=Depends(verify_token)):
    try:
        return await nachschlagen.suche(q, sitzung=_sitzung(request), nur_titel=nur_titel)
    except DienstFehler as f:
        raise _http(f) from f


@router.get("/nachschlag/artikel", response_model=nachschlagen.Nachschlagartikel, dependencies=[Depends(braucht("nachschlagen"))])
async def nachschlag_artikel(request: Request, buch: str = Query(max_length=200), pfad: str = Query(max_length=600), q: str = Query("", max_length=400),
                             anker: str = Query("", max_length=300), _=Depends(verify_token)):
    try:
        return await nachschlagen.artikel(buch, pfad, q, anker, _sitzung(request))
    except DienstFehler as f:
        raise _http(f) from f


@router.get("/nachschlag/bild/{werk}/{pfad:path}", dependencies=[Depends(braucht("nachschlagen", inhalt=True))])
async def nachschlag_bild(werk: str, pfad: str, _=Depends(verify_token_inhalt)):
    """`werk` ist ein Buch des Lexikons, keins dieser App (Namen im Pfad wie buch prüft core/auth.py als Buch der App)."""
    try:
        inhalt, art = await nachschlagen.bild(werk, pfad)
    except DienstFehler as f:
        raise _http(f) from f
    return Response(inhalt, media_type=art, headers={"Cache-Control": "private, max-age=604800", "X-Content-Type-Options": "nosniff"})


@router.post("/gespraech", response_class=StreamingResponse, dependencies=[Depends(braucht("ki"))])
async def fragen(f: gespraech.Frage, s: Sicht = Depends(sicht)):
    """Die Antwort als Strom aus Zeilen, je ein JSON (services/gespraech.py); schließt der Mensch ihn, hört die KI auf."""
    if f.stelle.buch and not await sichtbar.sieht(s, f.stelle.buch):
        raise HTTPException(404, "Buch nicht gefunden")
    if not ki.bereit:
        raise HTTPException(503, "Keine Leitstelle eingetragen")
    return StreamingResponse(gespraech.antworten(f, s), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
