"""BF-129: Angaben einer Sammlung prüfen. Die Vorschläge der Regeln, fremde Bücher heraus, Übernehmen nur des Angehakten."""

from tests.api.conftest import buch_erstellen, sammlung_erstellen


async def _heft(test_db, sammlung: int, nr: int, titel: str, autor: str, datei: str, band: str, sprache: str = "und") -> int:
    buch = await buch_erstellen(test_db, hash=f"h{nr}-{datei}", title=titel, author=autor, file_name=datei, language=sprache)
    await test_db.execute("UPDATE books SET sammlung_id = ?, band_nummer = ? WHERE id = ?", (sammlung, band, buch))
    await test_db.commit()
    return buch


async def test_vorschlaege_und_uebernehmen(client, auth_headers, test_db):
    s = await sammlung_erstellen(test_db, name="Sternenfahrer")
    # in der Reihenfolge des Hochladens angehängt: Band 1, 2, 3 statt der Nummern
    a = await _heft(test_db, s, 1, "Sternenfahrer - 2550 - Die Welt der tausend Monde", "Beispiel, Erna", "2550 - Die Welt.epub", "1")
    b = await _heft(test_db, s, 2, "Reise in die Leere", "Unbekannt", "2533 - Reise in die Leere.epub", "2", "de")
    c = await _heft(test_db, s, 3, "Ein fremder Roman", "Otto Muster", "2009 - Ein fremder Roman.epub", "3", "de")
    r = await client.get(f"/api/collections/{s}/pflege", headers=auth_headers)
    assert r.status_code == 200, r.text
    v = {x["buch_id"]: x for x in r.json()["vorschlaege"]}
    aenderung = {a_["feld"]: a_["neu"] for a_ in v[a]["aenderungen"]}
    assert aenderung == {"band": "2550", "titel": "Die Welt der tausend Monde", "autor": "Erna Beispiel", "sprache": "de"}
    assert {a_["feld"]: a_["neu"] for a_ in v[b]["aenderungen"]} == {"band": "2533", "autor": ""}
    assert v[c]["heraus"].startswith("Die Nummer 2009 steht nur im Dateinamen")

    r = await client.post(f"/api/collections/{s}/pflege", headers=auth_headers, json={"ids": [a, c]})
    assert r.json() == {"geaendert": 1, "herausgenommen": 1}, r.text
    buch = (await client.get(f"/api/books/{a}", headers=auth_headers)).json()
    assert (buch["band_nummer"], buch["title"], buch["author"], buch["language"]) == ("2550", "Die Welt der tausend Monde", "Erna Beispiel", "de")
    assert (await test_db.fetch_one("SELECT sammlung_id, band_nummer FROM books WHERE id = ?", (c,))) == {"sammlung_id": None, "band_nummer": ""}
    unberuehrt = await test_db.fetch_one("SELECT band_nummer, author FROM books WHERE id = ?", (b,))
    assert unberuehrt == {"band_nummer": "2", "author": "Unbekannt"}                  # nicht angehakt: bleibt


async def test_sammlung_fehlt(client, auth_headers):
    assert (await client.get("/api/collections/99999/pflege", headers=auth_headers)).status_code == 404
