"""Was über die Schnittstellen der Textstellen geht (HELF-685)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from backend.app.models.grenzen import Stelle, Textauszug

NAME_HOECHSTENS = 200
PFAD_HOECHSTENS = 1000


class Textstelle(BaseModel):
    """Eine Markierung, wie Klartext sie bekommt."""

    id: int
    text: str
    buch: str
    autor: str
    ort: str                                     # "Seite 47", "62 %"; leer, wo die Stelle keine Zahl nennt (EPUB)
    weg: str                                     # Pfad im Leser an dieser Stelle, ab der Adresse von BücherFreunde
    farbe: str
    name: str
    notiz: str


class Zielseite(BaseModel):
    """Eine Seite in Klartext, an die ein Zitat gehen kann."""

    bereich: str
    pfad: str
    titel: str
    bereich_name: str


class NeueSeite(BaseModel):
    """Was "Neue Seite" anlegen würde."""

    bereich: str
    bereich_name: str
    titel: str


class Seitenwahl(BaseModel):
    seiten: list[Zielseite]                      # ohne Suche: zuletzt benutzte zuerst
    neu: NeueSeite | None                        # None: Klartext hat keinen Bereich


class Uebernahme(BaseModel):
    text: Textauszug = Field(min_length=1)
    stelle: Stelle
    prozent: int | None = Field(default=None, ge=0, le=100)      # EPUB: wo im Buch, die Stelle selbst sagt es nicht
    bereich: str = Field(min_length=1, max_length=NAME_HOECHSTENS)
    pfad: str = Field(default="", max_length=PFAD_HOECHSTENS)     # leer: eine neue Seite mit `titel`
    titel: str = Field(default="", max_length=NAME_HOECHSTENS)


class Uebernommen(BaseModel):
    titel: str
