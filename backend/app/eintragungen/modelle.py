"""Daten der Eintragungen. Maße stehen in Blattpixeln: Eine Buchseite ist im Blatt immer `BREITE` breit, ihre Höhe folgt dem
Seitenverhältnis. Ein Zettel (Platz für Rechnungen, die nicht auf die Seite passen) liegt unter seiner Kachel über dem Gedruckten;
was auf ihm steht, trägt die Kennung der Kachel."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

BREITE = 800


class Rahmen(BaseModel):
    x: float
    y: float
    w: float = Field(gt=0)
    h: float = Field(gt=0)


class Kachel(Rahmen):
    """Ein Ausschnitt der Seite, der zum Schreiben bildschirmfüllend wird, meist eine Aufgabe."""
    id: str = Field(min_length=1, max_length=60)
    name: str = Field(default="", max_length=40)
    zettel: Rahmen | None = None                 # Platz und Ort auf der Seite; unten darf er hinausragen


class Buchangabe(BaseModel):
    """Die Angabe `buch` im Kopf eines Blatts: welche Seite unter der Tinte liegt. Unbekannte Angaben bleiben stehen."""
    model_config = ConfigDict(extra="allow")

    buch: int
    titel: str = ""
    seite: int = Field(ge=1)                     # Dateiseite, wie im Leser (?page=N)
    gedruckt: str = ""                           # Beschriftung im Buch
    durchgang: str                               # Kennung der Eintragung
    hoehe: float = Field(gt=0)                   # Höhe der Seite in Blattpixeln
    kacheln: list[Kachel] = Field(default_factory=list)


class Zettelmarke(BaseModel):
    """Ein beschriebener Zettel, wie ihn der Leser am Rand zeigt."""
    kachel: str
    name: str
    oben: float                                  # Oberkante der Aufgabe, zu der er gehört
    x: float
    y: float
    w: float
    h: float


class Eintragung(BaseModel):
    """Ein Durchgang auf einer Seite, ohne sein Blatt."""
    id: str
    buch: int
    seite: int
    nummer: int                                  # Durchgang dieser Seite, ab 1
    pfad: str
    fassung: str
    striche: int
    hoehe: float
    zettel: list[Zettelmarke] = Field(default_factory=list)
    angelegt_am: str
    geaendert_am: str
    adresse: str = ""                            # hier geht es zum Ausfüllen (Klartext)


class Schreibseite(BaseModel):
    """Ein Blatt in der Liste für Klartext."""
    id: str
    pfad: str
    fassung: str
    groesse: int
    angelegt_am: str
    geaendert_am: str
    geloescht_am: str | None = None
