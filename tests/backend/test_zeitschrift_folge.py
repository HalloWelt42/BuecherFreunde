"""BF-131: Erwartete und fehlende Ausgaben einer Zeitschrift nach ihrer Folge."""

from datetime import date

import pytest
from pydantic import ValidationError

from backend.app.zeitschrift.folge import erwartet, fehlend
from backend.app.zeitschrift.modelle import Ausgabe, Erscheinungsfolge


def test_monatlich_bis_heute():
    folge = Erscheinungsfolge(hefte_je_jahr=12, ab_jahr=2024)
    aus = erwartet(folge, date(2025, 3, 15))
    assert len(aus) == 12 + 3
    assert aus[-1] == Ausgabe(jahr=2025, nr=3)


def test_bis_jahr_begrenzt():
    assert len(erwartet(Erscheinungsfolge(hefte_je_jahr=4, ab_jahr=2000, bis_jahr=2001), date(2026, 6, 1))) == 8


def test_fehlend_ohne_sonderhefte():
    folge = Erscheinungsfolge(hefte_je_jahr=2, ab_jahr=2020, bis_jahr=2020)
    da = [Ausgabe(jahr=2020, nr=1), Ausgabe(jahr=2020, nr=2, sonderheft=True)]
    assert fehlend(folge, da, date(2026, 1, 1)) == [Ausgabe(jahr=2020, nr=2)]


def test_spanne_rueckwaerts_abgelehnt():
    with pytest.raises(ValidationError):
        Erscheinungsfolge(hefte_je_jahr=12, ab_jahr=2020, bis_jahr=2019)
