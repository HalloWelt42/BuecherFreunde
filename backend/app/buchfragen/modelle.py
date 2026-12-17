"""Was eine Frage an ein Buch ist und was sie belegt."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Stand = Literal["laeuft", "fertig", "fehler"]
FRAGE_HOECHSTENS = 1000


class Beleg(BaseModel):
    """Eine Stelle, auf die sich die Antwort stützt; `nr` ist die Zahl in eckigen Klammern im Text der Antwort."""

    nr: int
    seite: int | None = None                    # Seite der Datei, zum Springen
    gedruckt: str = ""                          # die gedruckte Seitenzahl, wenn bekannt
    auszug: str
    naehe: str = ""                             # sehr nah, verwandt


class Buchfrage(BaseModel):
    id: str
    book_id: int
    frage: str
    antwort: str = ""
    belege: list[Beleg] = Field(default_factory=list)
    modell: str = ""
    stand: Stand
    grund: str = ""
    gestellt_am: str


class FrageNeu(BaseModel):
    frage: str = Field(min_length=3, max_length=FRAGE_HOECHSTENS)
