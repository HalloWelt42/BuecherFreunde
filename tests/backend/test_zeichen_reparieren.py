"""BF-129: Falsch gelesenes UTF-8 in Angaben reparieren, Richtiges stehen lassen."""

import pytest

from backend.app.services.data_cleaner import bereinige_titel, zeichen_reparieren


@pytest.mark.parametrize("roh, richtig", [
    ("GÃŒnstlinge im All", "Günstlinge im All"),               # als ISO-8859-15 gelesen
    ("Die HeiÃ\x9fe Spur", "Die Heiße Spur"),                  # mit Steuerzeichen, ISO-8859-1
    ("fÃ¼r Ã¤ltere Leser", "für ältere Leser"),                # Windows-1252
    ("Zwischen den BÃ€rengrÃ€sern", "Zwischen den Bärengräsern"),
    ("Schöne Grüße", "Schöne Grüße"),                          # richtig bleibt richtig
    ("Ein schöner GrÃŒn-Ton", "Ein schöner Grün-Ton"),          # gemischt: je Wort
    ("Der T�rmer", "Der T�rmer"),                  # verloren bleibt, wie es ist
    ("", ""),
])
def test_zeichen_reparieren(roh, richtig):
    assert zeichen_reparieren(roh) == richtig


def test_bereinigen_repariert_vor_dem_entfernen_der_steuerzeichen():
    assert bereinige_titel("Die HeiÃ\x9fe Spur") == "Die Heiße Spur"
