"""BF-130: Der Lauf glättet Titel und Autor im Bestand; von Hand bearbeitete Bücher bleiben."""

from backend.app.angabenpflege.lauf import glaetten_lauf
from tests.api.conftest import buch_erstellen


async def test_lauf(test_db):
    a = await buch_erstellen(test_db, hash="g1", title="Kalte Spur: Roman (German Edition)", author="Muster, Erika")
    b = await buch_erstellen(test_db, hash="g2", title="Warme Spur", author="authors_sort")
    c = await buch_erstellen(test_db, hash="g3", title="Eigener Titel (German Edition)", author="Probe, Hans")
    await test_db.execute("UPDATE books SET manuell_bearbeitet = 1 WHERE id = ?", (c,))
    await test_db.commit()
    await glaetten_lauf.anstossen()
    await glaetten_lauf.warten()
    z = {r["id"]: (r["title"], r["author"]) for r in await test_db.fetch_all("SELECT id, title, author FROM books")}
    assert z[a] == ("Kalte Spur", "Erika Muster")
    assert z[b] == ("Warme Spur", "")
    assert z[c] == ("Eigener Titel (German Edition)", "Probe, Hans")
    gesamt, fertig, _ = await glaetten_lauf.zaehlen()
    assert gesamt == fertig
    await glaetten_lauf.stoppen()


async def test_wiki_in_sammlung(test_db, monkeypatch):
    from backend.app.angabenpflege import lauf
    w = await buch_erstellen(test_db, hash="w1", title="(anonymous)", author="(anonymous)")
    monkeypatch.setattr(lauf, "load_fulltext", lambda h: "Erfundenes\n" + "Quelle(n) und Bearbeiter des/der Artikel(s)\nGNU Free Documentation License" if h == "w1" else "")
    await glaetten_lauf.anstossen()
    await glaetten_lauf.warten()
    z = await test_db.fetch_one("SELECT b.title, c.name FROM books b JOIN collections c ON c.id = b.sammlung_id WHERE b.id = ?", (w,))
    assert (z["title"], z["name"]) == ("Erfundenes", "Wikibooks")
    await glaetten_lauf.stoppen()


async def test_ausreisser_in_sammlung(test_db, monkeypatch):
    from backend.app.angabenpflege import lauf
    c = await test_db.execute("INSERT INTO collections (name, description, color) VALUES ('Sternfahrer', '', '#000')")
    for k in range(10):
        b = await buch_erstellen(test_db, hash=f"s{k}", title=f"Band {k}", author="Erika Muster")
        await test_db.execute("UPDATE books SET sammlung_id = ? WHERE id = ?", (c.lastrowid, b))
    a = await buch_erstellen(test_db, hash="aus", title="0024 -Kalte Sonne", author="Erika Muster")
    await test_db.commit()
    monkeypatch.setattr(lauf, "load_fulltext", lambda h: "Sternfahrer 24" if h == "aus" else "")
    await glaetten_lauf.anstossen()
    await glaetten_lauf.warten()
    z = await test_db.fetch_one("SELECT sammlung_id, band_nummer FROM books WHERE id = ?", (a,))
    assert (z["sammlung_id"], z["band_nummer"]) == (c.lastrowid, "24")
    await glaetten_lauf.stoppen()


async def test_verknuepfung_folgt_dem_feld(test_db):
    """BF-146: ein Buch ohne verknüpfte Autoren wird verknüpft, auch von Hand bearbeitet; ein alter Anzeigename mit gleichem
    Schlüssel ("Erika Muster\\") nimmt die Form des Buchs an."""
    await test_db.execute("INSERT INTO authors (name, slug) VALUES ('Erika Muster\\', 'erika-muster')")
    a = await buch_erstellen(test_db, hash="v1", title="Ein Titel", author="Erika Muster")
    await test_db.execute("UPDATE books SET manuell_bearbeitet = 1 WHERE id = ?", (a,))
    await test_db.execute("DELETE FROM book_authors WHERE book_id = ?", (a,))
    await test_db.commit()
    await glaetten_lauf.anstossen()
    await glaetten_lauf.warten()
    z = await test_db.fetch_all("SELECT a.name FROM book_authors ba JOIN authors a ON a.id = ba.author_id WHERE ba.book_id = ?", (a,))
    assert [r["name"] for r in z] == ["Erika Muster"]
    await glaetten_lauf.stoppen()


async def test_platzhalter_auch_bei_hand_bearbeitet(test_db):
    """BF-146: "Unbekannt" fällt auch bei einem von Hand bearbeiteten Buch weg; ein echter Name bleibt dort."""
    a = await buch_erstellen(test_db, hash="p1", title="Ein Titel", author="Unbekannt")
    b = await buch_erstellen(test_db, hash="p2", title="Noch einer", author="Muster, Erika")
    await test_db.execute("UPDATE books SET manuell_bearbeitet = 1 WHERE id IN (?, ?)", (a, b))
    await test_db.commit()
    await glaetten_lauf.anstossen()
    await glaetten_lauf.warten()
    z = {r["id"]: r["author"] for r in await test_db.fetch_all("SELECT id, author FROM books")}
    assert z[a] == "" and z[b] == "Muster, Erika"
    await glaetten_lauf.stoppen()


async def test_autor_leeren(client, test_db):
    """BF-146: ein falscher Autor lässt sich leeren; das Buch hat danach keinen verknüpften Autor."""
    a = await buch_erstellen(test_db, hash="l1", title="Ein Titel", author="Erika Muster")
    r = await client.patch(f"/api/books/{a}", json={"author": ""})
    assert r.status_code == 200, r.text
    z = await test_db.fetch_one("SELECT author, (SELECT COUNT(*) FROM book_authors WHERE book_id = ?) AS n FROM books WHERE id = ?", (a, a))
    assert (z["author"], z["n"]) == ("", 0)


async def test_band_einer_kleinen_reihe(test_db):
    """BF-147: ein Buch findet über seinen Bandtitel in eine Reihe mit nur einem Band im Bestand, auch nach geglättetem Autor."""
    c = await test_db.execute("INSERT INTO collections (name, description, color, art) VALUES ('Gartenreihe', '', '#000', 'reihe')")
    drin = await buch_erstellen(test_db, hash="r1", title="Blaues Meer", author="Erika Muster")
    await test_db.execute("UPDATE books SET sammlung_id = ?, band_nummer = '2' WHERE id = ?", (c.lastrowid, drin))
    await test_db.execute("""INSERT INTO reihe_band (sammlung_id, sprache, nummer, titel, autor, isbn, jahr, quelle)
                             VALUES (?, 'de', 1, 'Grünes Tal : Roman', 'Erika Muster', '', 2014, 'dnb')""", (c.lastrowid,))
    lose = await buch_erstellen(test_db, hash="r2", title="Grünes Tal", author="Muster, Erika")
    await test_db.commit()
    await glaetten_lauf.anstossen()
    await glaetten_lauf.warten()
    z = await test_db.fetch_one("SELECT sammlung_id, band_nummer FROM books WHERE id = ?", (lose,))
    assert (z["sammlung_id"], z["band_nummer"]) == (c.lastrowid, "1")
    await glaetten_lauf.stoppen()
