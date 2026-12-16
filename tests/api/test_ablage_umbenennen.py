"""BF-129: Der Name einer Datei in der Kellerwolke folgt Titel und Autor, auch nach dem Ablegen."""

from backend.app.ablage import umbenennen as modul
from tests.api.conftest import buch_erstellen


class Wolke:
    bereit = True

    def __init__(self) -> None:
        self.umzuege: list[tuple[str, str, str]] = []

    async def ordner(self, pfad: str) -> dict:
        return {"id": pfad}

    async def umziehen(self, knoten: str, ordner: str, name: str) -> dict:
        self.umzuege.append((knoten, ordner, name))
        return {"name": name, "pfad": f"/{ordner}/{name}"}

    async def felder(self, knoten: str, felder: dict) -> None:
        pass


async def test_titel_geaendert_datei_folgt(client, auth_headers, test_db, monkeypatch):
    w = Wolke()
    monkeypatch.setattr(modul, "wolke", w)
    monkeypatch.setattr(modul.settings, "ablage_umbenennen_abstand_s", 0)
    buch = await buch_erstellen(test_db, hash="u1", title="Der T�rmer", author="Muster, Otto", file_name="2005 - Der Turmer.epub", file_format="epub")
    await test_db.execute("INSERT INTO ablage_datei(hash, knoten, name, pfad) VALUES ('u1', 'k1', ?, ?)",
                          (f"Der T�rmer - Muster, Otto [{buch}].epub", f"/Apps/BücherFreunde/Bücher/D/Der T�rmer - Muster, Otto [{buch}].epub"))
    await test_db.commit()
    r = await client.patch(f"/api/books/{buch}", headers=auth_headers, json={"title": "Der Türmer", "author": "Otto Muster"})
    assert r.status_code == 200, r.text
    await modul.umbenennen.anstossen()
    await modul.umbenennen.warten()
    assert w.umzuege[-1][2] == f"Der Türmer - Otto Muster [{buch}].epub"
    assert w.umzuege[-1][1].endswith("/Bücher/D")
    assert await modul.abweichungen() == []
    await modul.umbenennen.stoppen()
