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


def test_weitere_schreibweisen():
    """BF-138: Schreibweisen aus alten Ablagen; erfundene Zeitschriften."""
    from backend.app.zeitschrift.einordnen import schluessel
    a = heft("Ft 2007.01")
    assert (a.zeitschrift, a.ausgabe.jahr, a.ausgabe.nr) == ("Ft", 2007, 1)
    b = heft("Q.R. (022017)")
    assert (b.zeitschrift, b.ausgabe.jahr, b.ausgabe.nr) == ("Q.R.", 2017, 2)
    c = heft("DIE WOCHE - Nr. 13, 24.03.2022")
    assert (c.zeitschrift, c.ausgabe.jahr, c.ausgabe.nr) == ("DIE WOCHE", 2022, 13)
    d = heft("DIE-WOCHE-gesamt-15-2022-07.04.2022")
    assert (d.zeitschrift, d.ausgabe.nr) == ("DIE WOCHE", 15)
    e = heft("(Ebook - German) Probe-Magazin - Ausgabe 05.2003")
    assert (e.zeitschrift, e.ausgabe.jahr, e.ausgabe.nr) == ("Probe-Magazin", 2003, 5)
    assert schluessel("F't Magazin") == schluessel("Ft") and schluessel("Probe-Magazin") != schluessel("Probe")


def test_hefttitel():
    from backend.app.zeitschrift.einordnen import hefttitel
    assert hefttitel("Probe", 2007, 3, False) == "Probe 03/2007"
    assert hefttitel("Probe", 2025, 2, True, "Basteln") == "Probe Sonderheft (Basteln) 02/2025"
    assert hefttitel("Probe", 2025, None, True) == "Probe Sonderheft 2025"
