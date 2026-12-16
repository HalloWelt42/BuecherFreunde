"""Was eine Zeitschrift ausmacht: die Art der Sammlung, ihre Erscheinungsfolge und die Ausgabe eines Hefts."""

from __future__ import annotations

from typing import Annotated, Literal

from annotated_types import Ge, Le
from pydantic import BaseModel, model_validator

from backend.app.models.grenzen import Jahr

Sammlungsart = Literal["reihe", "zeitschrift"]     # Reihe: Bände 1, 2, 3; Zeitschrift: Jahrgang und Ausgabe
ART_VORGABE: Sammlungsart = "reihe"
HEFTE_JE_JAHR_HOECHSTENS = 366                     # täglich
Heftzahl = Annotated[int, Ge(1), Le(HEFTE_JE_JAHR_HOECHSTENS)]
Ausgabenummer = Annotated[int, Ge(1), Le(HEFTE_JE_JAHR_HOECHSTENS)]


class Erscheinungsfolge(BaseModel):
    """Wie oft eine Zeitschrift erscheint und in welchen Jahren; danach richten sich die Lücken. Ohne `bis_jahr` bis heute."""

    hefte_je_jahr: Heftzahl
    ab_jahr: Jahr
    bis_jahr: Jahr | None = None

    @model_validator(mode="after")
    def _spanne(self) -> Erscheinungsfolge:
        if self.bis_jahr is not None and self.bis_jahr < self.ab_jahr:
            raise ValueError("Das letzte Jahr liegt vor dem ersten")
        return self


class Ausgabe(BaseModel, frozen=True):
    """Ein Heft einer Zeitschrift: Jahrgang und Nummer im Jahr; ein Sonderheft zählt nicht zur Folge."""

    jahr: Jahr
    nr: Ausgabenummer | None = None
    sonderheft: bool = False
