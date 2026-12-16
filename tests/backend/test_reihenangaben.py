"""BF-129: Band, reiner Titel und Autor eines Buchs, dessen Sammlung feststeht."""

import pytest

from backend.app.services.reihenangaben import autor_einheitlich, lesen

REIHE = "Sternenfahrer"


@pytest.mark.parametrize("titel, datei, band, rein, quelle", [
    ("Sternenfahrer - 2550 - Die Welt der tausend Monde", "2550 - Die Welt der tausend Monde.epub", "2550", "Die Welt der tausend Monde", "titel"),
    ("Sternenfahrer - 2547- Der lange Weg", "2547 - Der lange Weg.epub", "2547", "Der lange Weg", "titel"),
    ("Sternfahrer - 2546 - 26 Minuten bis Vega", "2546 - 26 Minuten bis V.epub", "2546", "26 Minuten bis Vega", "titel"),   # verschrieben
    ("2543 - Sternenfahrer - Flucht nach Talon", "2543 - Flucht_nach_Talon.epub", "2543", "Flucht nach Talon", "titel"),
    ("2544 - Gefangene des Nebels", "2544 - Gefangene_des_Nebels.epub", "2544", "Gefangene des Nebels", "titel"),
    ("SF 2541", "2541 - Geheimprojekt_Sternstaub.epub", "2541", "Geheimprojekt Sternstaub", "titel"),             # Abkürzung
    ("Reise in die Leere", "2533 - Reise in die Leere.epub", "2533", "Reise in die Leere", "dateiname"),
    ("2486 Wispern im All", "2486 - Wispern im All.epub", "2486", "Wispern im All", "dateiname"),
    ("Der Raum-Licht-Taucher", "1390 - Der Raum-Licht-Taucher.epub", "1390", "Der Raum-Licht-Taucher", "dateiname"),
    ("", "0412 - Der Nebelmond.pdf", "412", "Der Nebelmond", "dateiname"),
])
def test_band_und_titel(titel, datei, band, rein, quelle):
    e = lesen(titel, "", datei, REIHE)
    assert (e.band, e.titel, e.quelle, e.zweifel) == (band, rein, quelle, "")


def test_ohne_nummer_kein_band():
    e = lesen("Ein Bericht über Wälder", "", "bericht_waelder.epub", REIHE)
    assert (e.band, e.titel) == ("", "Ein Bericht über Wälder")


def test_autor_im_dateinamen_zaehlt_nicht():
    assert lesen("", "Erna Beispiel", "2550 - Die Welt - Erna Beispiel.epub", REIHE).titel == "Die Welt"


def test_titel_und_datei_widersprechen():
    assert lesen("Sternenfahrer - 12 - Das Tor", "", "13 - Das Tor.epub", REIHE).zweifel == "Titel nennt Band 12, Dateiname Band 13"


@pytest.mark.parametrize("autor, titel, erwartet", [
    ("Beispiel, Erna", "", "Erna Beispiel"),
    ("Beispiel, Erna; Muster, Otto", "", "Erna Beispiel; Otto Muster"),
    ("Unbekannt", "", ""),
    ("Geheimprojekt Sternstaub", "Geheimprojekt Sternstaub", ""),
    ("Erna Beispiel", "Das Tor", "Erna Beispiel"),
])
def test_autor_einheitlich(autor, titel, erwartet):
    assert autor_einheitlich(autor, titel) == erwartet
