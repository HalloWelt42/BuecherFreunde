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
