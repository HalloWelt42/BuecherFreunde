"""Welche Ausgaben eine Zeitschrift nach ihrer Folge haben sollte und welche davon fehlen."""

from __future__ import annotations

from datetime import date

from backend.app.zeitschrift.modelle import Ausgabe, Erscheinungsfolge


def erwartet(folge: Erscheinungsfolge, heute: date | None = None) -> list[Ausgabe]:
    """Alle Ausgaben der Folge, im laufenden Jahr nur bis zur Nummer, die nach dem Kalender schon erschienen ist."""
    heute = heute or date.today()
    bis = min(folge.bis_jahr or heute.year, heute.year)
    aus = []
    for jahr in range(folge.ab_jahr, bis + 1):
        letzte = folge.hefte_je_jahr
        if jahr == heute.year:
            anteil = (heute.timetuple().tm_yday) / (366 if jahr % 4 == 0 and (jahr % 100 or jahr % 400 == 0) else 365)
            letzte = max(1, min(folge.hefte_je_jahr, int(folge.hefte_je_jahr * anteil + 0.999)))
        aus += [Ausgabe(jahr=jahr, nr=n) for n in range(1, letzte + 1)]
    return aus


def fehlend(folge: Erscheinungsfolge, vorhanden: list[Ausgabe], heute: date | None = None) -> list[Ausgabe]:
    """Erwartete Ausgaben, die nicht da sind; Sonderhefte zählen weder als vorhanden noch als fehlend."""
    da = {(a.jahr, a.nr) for a in vorhanden if not a.sonderheft}
    return [a for a in erwartet(folge, heute) if (a.jahr, a.nr) not in da]
