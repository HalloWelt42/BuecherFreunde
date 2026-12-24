"""Eine Buchseite mit ihren Eintragungen als PDF: die Originalseite, darüber die Tinte als Vektoren; je beschriebenem Zettel eine
eigene Seite dahinter. Das Original bleibt unberührt, gearbeitet wird auf einer Kopie."""

from __future__ import annotations

from pathlib import Path

import fitz

from backend.app.eintragungen.blatt import Blatt
from backend.app.eintragungen.modelle import Kachel, Rahmen


def _legen(seite: fitz.Page, svg: str, ziel: fitz.Rect) -> None:
    with fitz.open(stream=svg.encode("utf-8"), filetype="svg") as bild, fitz.open("pdf", bild.convert_to_pdf()) as tinte:
        seite.show_pdf_page(ziel, tinte, 0, keep_proportion=False)


def pdf(original: Path, blatt: Blatt) -> bytes:
    nr = blatt.buch.seite - 1
    with fitz.open(str(original)) as quelle, fitz.open() as aus:
        if not 0 <= nr < quelle.page_count:
            raise IndexError(blatt.buch.seite)
        aus.insert_pdf(quelle, from_page=nr, to_page=nr)
        seite = aus[0]
        seite.remove_rotation()                              # die Tinte gilt für die Seite, wie sie zu sehen ist
        if blatt.auf():
            _legen(seite, blatt.ebene(), seite.rect)
        punkte = seite.rect.width / blatt.breite
        for k in blatt.buch.kacheln:
            if k.zettel and blatt.auf(k.id):
                _zettel(aus, blatt, k, k.zettel, seite.rect, punkte)
        return aus.tobytes(garbage=3, deflate=True)


def _zettel(aus: fitz.Document, blatt: Blatt, kachel: Kachel, z: Rahmen, format_: fitz.Rect, punkte: float) -> None:
    seite = aus.new_page(width=format_.width, height=format_.height)
    rand = format_.width * 0.07
    ort = f"Seite {blatt.buch.gedruckt or blatt.buch.seite}"
    seite.insert_text((rand, rand + 12), f"Zettel zu {ort}" + (f", Aufgabe {kachel.name}" if kachel.name else ""), fontsize=12, fontname="helv")
    m = min(punkte * 1.4, (format_.width - 2 * rand) / z.w, (format_.height - 3 * rand - 20) / z.h)
    _legen(seite, blatt.zettel(kachel), fitz.Rect(rand, rand + 26, rand + z.w * m, rand + 26 + z.h * m))
