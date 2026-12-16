"""BF-129: Ein Umschlagbild auf weißer Fläche kommt ohne den Rand."""

from PIL import Image

from backend.app.services.deckblatt import randlos


def test_weisser_rand_faellt_weg():
    bild = Image.new("RGB", (400, 600), "white")
    bild.paste(Image.new("RGB", (340, 520), (200, 40, 30)), (30, 40))
    assert randlos(bild).size == (340, 520)


def test_bild_ohne_rand_bleibt():
    bild = Image.new("RGB", (400, 600), (200, 40, 30))
    bild.paste(Image.new("RGB", (100, 100), "white"), (0, 0))
    assert randlos(bild).size == (400, 600)


def test_kleines_motiv_ist_kein_rand():
    bild = Image.new("RGB", (400, 600), "white")
    bild.paste(Image.new("RGB", (100, 100), "black"), (150, 250))
    assert randlos(bild).size == (400, 600)


def test_kleiner_umschlag_auf_weisser_flaeche():
    bild = Image.new("RGB", (420, 620), "white")
    bild.paste(Image.new("RGB", (170, 270), (20, 40, 60)), (125, 175))
    assert randlos(bild).size == (170, 270)
