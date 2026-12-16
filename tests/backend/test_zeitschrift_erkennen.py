"""BF-131: Hefte am Namen erkennen; Romane mit Zahlen sind keine Hefte."""

from datetime import date

import pytest

from backend.app.zeitschrift.erkennen import heft

HEUTE = date(2026, 12, 16)


@pytest.mark.parametrize(("titel", "datei", "name", "jahr", "nr", "sonder"), [
    ("Testheft (07/2017)", "", "Testheft", 2017, 7, False),
    ("Testheft Magazin 02/2026", "", "Testheft Magazin", 2026, 2, False),
    ("", "Wochenblatt 02_2017 - Unbekannt.pdf", "Wochenblatt", 2017, 2, False),
    ("Spielheft Technik 09-2010", "", "Spielheft Technik", 2010, 9, False),
    ("Die Woche Nr. 41/2017 (05.10.2017)", "", "Die Woche", 2017, 41, False),
    ("Testheft Magazin Sonderheft (Basteln) - 02 2025", "", "Testheft Magazin", 2025, 2, True),
])
def test_erkannt(titel, datei, name, jahr, nr, sonder):
    h = heft(titel, datei, HEUTE)
    assert h is not None
    assert (h.zeitschrift, h.ausgabe.jahr, h.ausgabe.nr, h.ausgabe.sonderheft) == (name, jahr, nr, sonder)


@pytest.mark.parametrize("titel", [
    "1996.2 - Fahrt am Nordufer", "Inspektor Probe 16", "Eine kleine Geschichte der Uhren", "Probe Treffen 03.04.2021",
    "Testheft (07/2099)", "2020 02 17 Satzung", "Die Musters 1: Die Fährte",
])
def test_kein_heft(titel):
    assert heft(titel, "", HEUTE) is None
