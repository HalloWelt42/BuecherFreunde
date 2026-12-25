"""Klartext sucht in den Markierungen des Kontos (HELF-685): jedes Wort muss in Text, Buch, Autor, Name oder Notiz stehen, die
jüngste zuerst; ohne Suchwort die jüngsten. Verglichen wird hier und nicht in der Datenbank, deren LIKE Ä und ä unterscheidet."""

from __future__ import annotations

from backend.app.core.database import db
from backend.app.familie.sichtbar import Sicht
from backend.app.textstellen import zitat
from backend.app.textstellen.modelle import Textstelle


async def suchen(q: str, profil: str, sicht: Sicht, anzahl: int) -> list[Textstelle]:
    woerter = q.casefold().split()
    bedingung, werte = sicht.bedingung("b.id")
    zeilen = await db.fetch_all(f"""SELECT h.id, h.book_id, h.cfi_range, h.color, h.text_snippet, h.label_name, h.label_note, b.title, b.author
                                    FROM book_highlights h JOIN books b ON b.id = h.book_id
                                    WHERE h.profil_id = ? AND trim(h.text_snippet) != '' AND {bedingung}
                                    ORDER BY h.created_at DESC, h.id DESC""", (profil, *werte))
    treffer: list[Textstelle] = []
    for z in zeilen:
        text = zitat.fliessend(z["text_snippet"])
        heu = " ".join((text, z["title"] or "", z["author"] or "", z["label_name"], z["label_note"])).casefold()
        if not all(w in heu for w in woerter):
            continue
        treffer.append(Textstelle(id=z["id"], text=text, buch=z["title"] or "", autor=z["author"] or "", ort=zitat.ort(z["cfi_range"]),
                                  weg=zitat.weg(z["book_id"], z["cfi_range"]), farbe=z["color"], name=z["label_name"], notiz=z["label_note"]))
        if len(treffer) == anzahl:
            break
    return treffer
