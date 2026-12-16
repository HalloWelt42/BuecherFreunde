"""Die Hefte einer Zeitschrift nach Jahrgängen (BF-131): je Jahr die Plätze der Folge mit dem Heft oder leer, dazu die
Sonderhefte und Hefte ohne Nummer. Ohne Erscheinungsfolge gibt es nur Plätze für Hefte, die da sind."""

from __future__ import annotations

from collections import defaultdict
from datetime import date

from pydantic import BaseModel

from backend.app.zeitschrift.folge import erwartet
from backend.app.zeitschrift.modelle import Erscheinungsfolge


class Heftplatz(BaseModel):
    nr: int
    buch_ids: list[int] = []                 # leer: die Ausgabe fehlt; mehr als eins: doppelt da


class Jahrgang(BaseModel):
    jahr: int
    ausgaben: list[Heftplatz]
    sonderhefte: list[int] = []
    fehlend: int = 0


class Jahrgaenge(BaseModel):
    folge: Erscheinungsfolge | None
    jahrgaenge: list[Jahrgang]               # das neueste Jahr zuerst
    ohne_jahr: list[int] = []                # Hefte ohne Jahrgang
    fehlend: int = 0


def ordnen(hefte: list[dict], folge: Erscheinungsfolge | None, heute: date | None = None) -> Jahrgaenge:
    """`hefte`: id, ausgabe_jahr, ausgabe_nr, sonderheft je Buch."""
    plaetze: dict[int, dict[int, list[int]]] = defaultdict(dict)
    sonder: dict[int, list[int]] = defaultdict(list)
    ohne: list[int] = []
    for h in hefte:
        jahr, nr = h["ausgabe_jahr"], h["ausgabe_nr"]
        if jahr is None:
            ohne.append(h["id"])
        elif h["sonderheft"] or nr is None:
            sonder[jahr].append(h["id"])
        else:
            plaetze[jahr].setdefault(nr, []).append(h["id"])
    if folge:
        for a in erwartet(folge, heute):
            plaetze[a.jahr].setdefault(a.nr or 0, [])
    jahre = sorted(set(plaetze) | set(sonder), reverse=True)
    liste = []
    for j in jahre:
        ausgaben = [Heftplatz(nr=n, buch_ids=ids) for n, ids in sorted(plaetze[j].items())]
        liste.append(Jahrgang(jahr=j, ausgaben=ausgaben, sonderhefte=sonder[j], fehlend=sum(1 for a in ausgaben if not a.buch_ids)))
    return Jahrgaenge(folge=folge, jahrgaenge=liste, ohne_jahr=ohne, fehlend=sum(j.fehlend for j in liste))
