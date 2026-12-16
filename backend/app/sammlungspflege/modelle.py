"""Formen der Pflege einer Sammlung (BF-129)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from backend.app.models.grenzen import AUSWAHL_HOECHSTENS, Nr

Feld = Literal["band", "titel", "autor", "sprache"]
Herkunft = Literal["regel", "quelle", "ki"]
FELDER: tuple[Feld, ...] = ("band", "titel", "autor", "sprache")
SPALTE: dict[Feld, str] = {"band": "band_nummer", "titel": "title", "autor": "author", "sprache": "language"}


class Buchstand(BaseModel):
    """Ein Buch der Sammlung, wie es dasteht."""

    id: int
    titel: str = ""
    autor: str = ""
    dateiname: str = ""
    band: str = ""
    sprache: str = ""


class Aenderung(BaseModel):
    feld: Feld
    alt: str
    neu: str
    herkunft: Herkunft
    grund: str = ""


class Buchvorschlag(BaseModel):
    """Was sich an einem Buch ändern soll; `heraus` mit Grund: es gehört nicht in die Sammlung."""

    buch_id: int
    titel: str                                   # wie es jetzt dasteht, zum Erkennen
    dateiname: str
    aenderungen: list[Aenderung] = []
    heraus: str = ""
    zweifel: list[str] = []                       # was der Nutzer selbst ansehen sollte, ändert nichts


class Pflegeansicht(BaseModel):
    sammlung_id: int
    name: str
    buecher: int                                 # so viele Bücher hat die Sammlung
    vorschlaege: list[Buchvorschlag]             # nur Bücher, an denen sich etwas ändern soll oder die Zweifel haben


class Uebernehmen(BaseModel):
    ids: list[Nr] = Field(min_length=1, max_length=AUSWAHL_HOECHSTENS)


class Uebernommen(BaseModel):
    geaendert: int
    herausgenommen: int
