"""Buchseiten ausfüllen (HELF-609): Aufgaben erkennen, Blatt lesen, Ebene und PDF bauen; die Seiten sind erfunden."""

import json

import fitz
import pytest

from backend.app.eintragungen import aufgaben, ausgabe, blatt, seitenbild
from backend.app.eintragungen.modelle import Buchangabe, Kachel, Rahmen

A4 = (595, 842)


def seite_mit(texte: list[tuple[float, float, str]], groesse=A4) -> fitz.Document:
    doc = fitz.open()
    s = doc.new_page(width=groesse[0], height=groesse[1])
    for x, y, t in texte:
        s.insert_text((x, y), t, fontsize=11, fontname="hebo" if t[:1].isdigit() and len(t) < 3 else "helv")
    return doc


def strich(nr: str, x: float, y: float, b: float = 40) -> str:
    """Ein Strich, wie Klartext ihn schreibt: Umriss und Rohpunkte in Hundertsteln."""
    p = f"{round(x * 100)},{round(y * 100)},0,500,0,0;{round(b * 100)},0,100,0,0,0"
    return (f'<path id="{nr}" fill="#1f4fb8" d="M{x} {y}h{b}v3h-{b}z" kt:w="fueller" kt:f="farbe-blau" kt:s="2.5" kt:t="1" kt:p="{p}"/>')


def auf_zettel(zeile: str, kachel: str = "k1") -> str:
    return zeile.replace("<path ", f'<path kt:zettel="{kachel}" ')


def angabe(**mehr) -> Buchangabe:
    return Buchangabe(**{"buch": 7, "titel": "Zahlen & Wege", "seite": 1, "durchgang": "d-1", "hoehe": 1132.1,
                         "kacheln": [Kachel(id="k1", name="1", x=40, y=100, w=350, h=120, zettel=Rahmen(x=40, y=226, w=350, h=262))], **mehr})


def mit_tinte(*zeilen: str, **mehr) -> str:
    return blatt.leer(angabe(**mehr)).replace('<g id="tinte" fill-rule="nonzero">\n', '<g id="tinte" fill-rule="nonzero">\n' + "\n".join(zeilen) + "\n")


# -- Aufgaben -----------------------------------------------------------------------------------------------------------------

def namen(doc: fitz.Document) -> list[str]:
    return [k.name for k in aufgaben.kacheln(doc[0])]


def test_zwei_spalten_und_seitenzahl():
    doc = seite_mit([(280, 30, "Brüche"), (50, 120, "1"), (70, 120, "Kürze die Brüche."), (320, 120, "2"), (340, 120, "Erweitere."),
                     (50, 300, "3"), (70, 300, "Rechne im Kopf."), (320, 300, "4"), (340, 300, "Wie viel ist 12 mal 7?"), (300, 830, "47")])
    ks = {k.name: k for k in aufgaben.kacheln(doc[0])}
    assert list(ks) == ["1", "2", "3", "4"]
    assert ks["1"].x + ks["1"].w <= ks["2"].x + 1 and ks["1"].y + ks["1"].h <= ks["3"].y + 1       # nebeneinander, untereinander
    assert all(k.x >= 0 and k.y >= 0 and k.x + k.w <= 800 and k.y + k.h <= 1133 for k in ks.values())


def test_breite_aufgabe_wird_links_und_rechts_geteilt():
    doc = seite_mit([(50, 120, "1"), (70, 120, "Setze die Reihe fort und schreibe unter jede Zahl, wie du sie gefunden hast."), (50, 300, "2"), (70, 300, "Kurz.")])
    ks = aufgaben.kacheln(doc[0])
    assert [k.name for k in ks][:2] == ["1 li", "1 re"]
    assert ks[0].x + ks[0].w > ks[1].x                                                             # sie überlappen


def test_zahlen_im_text_sind_keine_aufgaben():
    doc = seite_mit([(50, 100, "Im Jahr"), (50, 115, "1950 lebten hier 12 Familien."), (50, 160, "5. Zeichne das Dorf."), (50, 260, "6. Schreibe auf."),
                     (50, 275, "3 Sätze genügen."), (50, 380, "7. Rechne.")])
    assert [n.split()[0] for n in namen(doc)] == [n for n in ("5", "6", "7") for _ in range(sum(x.startswith(n) for x in namen(doc)))]
    assert {n.split()[0] for n in namen(doc)} == {"5", "6", "7"}


def test_ohne_nummern_teilen_luecken_die_seite():
    doc = fitz.open()
    s = doc.new_page(width=595, height=842)
    for oben in (100, 340, 600):
        s.draw_rect(fitz.Rect(60, oben, 300, oben + 150), fill=(0.2, 0.2, 0.2))
    assert namen(doc) == ["A", "B", "C"]


def test_registerzahlen_und_achsen_zaehlen_nicht():
    rand = [(565, 100 + 60 * i, str(i + 1)) for i in range(6)]
    achse = [(100 + 40 * i, 480, str(i + 3)) for i in range(5)]
    doc = seite_mit([(50, 120, "2"), (70, 120, "Leon fragt seine Klasse."), (50, 400, "3"), (70, 400, "Zeichne."), *rand, *achse])
    assert {n.split()[0] for n in namen(doc)} == {"2", "3"}


def test_uebung_geht_vor_aufzaehlung_im_merkkasten():
    doc = seite_mit([(50, 100, "Übung 13 Notiere."), (50, 200, "Übung 14 Betrachte."),
                     *[(70, 500 + 30 * i, f"{i + 1}. Eine Spiegelung ist treu.") for i in range(4)]])
    assert {n.split()[0] for n in namen(doc)} == {"13", "14"}


def test_hohe_und_breite_aufgabe_wird_auch_untereinander_geteilt():
    ks = aufgaben._teilen("1", 20, 40, 780, 1080)
    assert [k.name for k in ks] == ["1 ob li", "1 ob re", "1 un li", "1 un re"] and all(k.w <= 480 and k.h <= 560 for k in ks)


def test_leere_seite_ist_trotzdem_beschreibbar():
    assert aufgaben.kacheln(seite_mit([])[0])


# -- Blatt --------------------------------------------------------------------------------------------------------------------

def test_leeres_blatt_nennt_seine_seite():
    b = blatt.lesen(blatt.leer(angabe()))
    assert (b.buch.titel, b.breite, b.hoehe, b.elemente) == ("Zahlen & Wege", 800, 1132.1, [])


def test_ebene_ohne_rohdaten_und_ohne_zettel():
    b = blatt.lesen(mit_tinte(strich("s-1", 60, 120), strich("s-2", 60, 250), auf_zettel(strich("s-3", 60, 350))))
    ebene = b.ebene()
    assert ebene.count("<path") == 2 and "M60 350" not in ebene and "kt:" not in ebene and 'viewBox="0 0 800 1132.1"' in ebene
    zettel = b.zettel(b.buch.kacheln[0])
    assert "M60 350" in zettel and "M60 120" not in zettel and "M60 250" not in zettel and blatt.ZETTELGRUND in zettel


@pytest.mark.parametrize("boese", ['<path d="M0 0" onload="x()"/>', '<image href="https://example.org/x.png"/>', '<path d="M0 0" fill="url(#x)"/>',
                                   "<script>x()</script>", '<foreignObject><b/></foreignObject>'])
def test_ebene_traegt_nur_tinte(boese):
    b = blatt.lesen(mit_tinte(boese))
    ebene = b.ebene()
    assert not any(w in ebene for w in ("onload", "href", "url(", "script", "foreign"))


@pytest.mark.parametrize("text", ["", "kein svg", "<svg xmlns='http://www.w3.org/2000/svg'/>", '<!DOCTYPE svg [<!ENTITY a "b">]><svg/>'])
def test_fremdes_ist_kein_blatt(text):
    with pytest.raises(blatt.BlattFehler):
        blatt.lesen(text)


def test_unbekannte_angaben_bleiben_lesbar():
    kopf = angabe(spaeter={"a": 1})
    assert json.loads(blatt.lesen(blatt.leer(kopf)).buch.model_dump_json())["spaeter"] == {"a": 1}


# -- Bild und PDF -------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("drehung", [0, 90])
def test_seitenbild_und_pdf(tmp_path, drehung):
    doc = seite_mit([(50, 120, "1"), (70, 120, "Rechne.")])
    doc[0].set_rotation(drehung)
    datei = tmp_path / "buch.pdf"
    doc.save(datei)
    assert seitenbild.bild(datei, 1, 800)[8:12] == b"WEBP"
    with pytest.raises(IndexError):
        seitenbild.bild(datei, 2, 800)

    hoehe = round(800 * doc[0].rect.height / doc[0].rect.width, 2)
    b = blatt.lesen(mit_tinte(strich("s-1", 400, 300, 200), auf_zettel(strich("s-2", 60, 350)), hoehe=hoehe))
    with fitz.open("pdf", ausgabe.pdf(datei, b)) as aus:
        assert aus.page_count == 2 and "Rechne." in aus[0].get_text() and "Zettel zu Seite 1, Aufgabe 1" in aus[1].get_text()
        bild = aus[0].get_pixmap(matrix=fitz.Matrix(800 / aus[0].rect.width, 800 / aus[0].rect.width))
        r, g, bl = bild.pixel(500, 301)
        assert bl > r + 60, (r, g, bl)                      # der blaue Strich liegt an seiner Stelle
        assert bild.pixel(300, 301) == (255, 255, 255)


def test_feste_breiten():
    assert [seitenbild.breite_waehlen(b) for b in (1, 801, 9000)] == [800, 1600, 3200]
