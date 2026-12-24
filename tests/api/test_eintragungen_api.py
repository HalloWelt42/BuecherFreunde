"""Buchseiten ausfüllen (HELF-609) über die Schnittstelle: Durchgänge im Leser, Blätter für Klartext; Buch und Seite erfunden."""

import fitz
import pytest
from httpx import ASGITransport, AsyncClient

from backend.app.core.config import settings
from backend.app.eintragungen import begleiter, dienst, kontakt
from backend.app.main import app
from backend.app.services.storage import get_storage_path
from tests.api.conftest import FUNDUS_SCHLUESSEL, buch_erstellen, verwaltung
from tests.backend.test_eintragungen import seite_mit, strich

KLARTEXT = "kw_app_test_klartext"
WEG = "/api/v1/schreiben/blaetter"


@pytest.fixture
async def buch(test_db, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "storage_dir", tmp_path / "ablage")
    monkeypatch.setattr(settings, "klartext_url", "https://klartext.example.org/")
    ordner = get_storage_path("ausfuellen1")
    ordner.mkdir(parents=True)
    doc = seite_mit([(50, 120, "1"), (70, 120, "Kürze."), (50, 300, "2"), (70, 300, "Rechne.")])
    doc.new_page()
    doc.save(ordner / "original.pdf")
    return await buch_erstellen(test_db, hash="ausfuellen1", title="Zahlen: Wege_5 (Heft)", file_name="original.pdf", page_count=2)


@pytest.fixture
async def klartext(test_db, monkeypatch):
    from appkern.anmeldung import Konto
    from backend.app.core import auth

    bisher = auth.anmeldung

    class Mit:
        async def pruefen(self, token):
            return Konto(id="1", name="admin", app="Klartext") if token == KLARTEXT else await bisher.pruefen(token)

    monkeypatch.setattr(auth, "anmeldung", Mit())
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test", headers={"Authorization": f"Bearer {KLARTEXT}"}) as c:
        yield c


def beschrieben(text: str, *striche: str) -> str:
    return text.replace("</g>\n</svg>", "\n".join(striche) + "\n</g>\n</svg>")


async def test_ausfuellen_schreiben_zeigen(client, klartext, buch):
    weg = f"/api/books/{buch}/eintragungen"
    assert (await client.get(weg)).json() == {"ausfuellen": True, "eintragungen": []}
    e = (await client.post(weg, json={"seite": 1})).json()
    assert e["nummer"] == 1 and e["striche"] == 0 and e["pfad"].startswith("Zahlen Wege_5 (Heft)/Seite 1 ")
    assert e["adresse"].startswith("https://klartext.example.org/buecherfreunde/buecherfreunde:5b0c7a52-6f1e-4d5b-9a35-b0c5e17e0609/Zahlen_Wege%5F5_%28Heft%29/Seite_1_")
    assert (await client.post(weg, json={"seite": 1, "neu": True})).json()["id"] == e["id"]        # der erste ist noch leer

    liste = await klartext.get(WEG)
    assert [b["id"] for b in liste.json()] == [e["id"]]
    assert (await klartext.get(WEG, headers={"If-None-Match": liste.headers["etag"]})).status_code == 304
    r = await klartext.get(f"{WEG}/{e['id']}")
    marke = r.headers["etag"]
    neu = beschrieben(r.text, strich("s-1", 100, 200))
    assert (await klartext.put(f"{WEG}/{e['id']}", content=neu)).status_code == 428
    r = await klartext.put(f"{WEG}/{e['id']}", content=neu.encode(), headers={"If-Match": marke})
    assert r.status_code == 200, r.text
    assert (await klartext.put(f"{WEG}/{e['id']}", content=neu.encode(), headers={"If-Match": marke})).status_code == 412

    [jetzt] = (await client.get(weg)).json()["eintragungen"]
    assert jetzt["striche"] == 1 and jetzt["fassung"] == r.json()["fassung"]
    ebene = await client.get(f"{weg}/{e['id']}/ebene.svg")
    assert ebene.headers["content-type"] == "image/svg+xml" and "M100 200" in ebene.text
    pdf = await client.get(f"{weg}/{e['id']}/seite.pdf")
    assert pdf.status_code == 200 and fitz.open("pdf", pdf.content).page_count == 1

    zweiter = (await client.post(weg, json={"seite": 1, "neu": True})).json()
    assert zweiter["nummer"] == 2 and zweiter["id"] != e["id"] and zweiter["pfad"].endswith(" (2).handschrift.svg")
    assert (await client.post(weg, json={"seite": 1})).json()["id"] == zweiter["id"]               # weiter geht es im jüngsten


async def test_papierkorb_und_zurueck(client, klartext, buch):
    e = (await client.post(f"/api/books/{buch}/eintragungen", json={"seite": 1})).json()
    assert (await klartext.delete(f"{WEG}/{e['id']}")).status_code == 204
    assert (await klartext.get(WEG)).json() == [] and (await client.get(f"/api/books/{buch}/eintragungen")).json()["eintragungen"] == []
    assert [b["id"] for b in (await klartext.get(WEG, params={"geloescht": True})).json()] == [e["id"]]
    assert (await klartext.post(f"{WEG}/{e['id']}/zurueck")).status_code == 204
    assert len((await klartext.get(WEG)).json()) == 1


async def test_nur_passende_blaetter(client, klartext, buch, monkeypatch):
    a = (await client.post(f"/api/books/{buch}/eintragungen", json={"seite": 1})).json()
    b = (await client.post(f"/api/books/{buch}/eintragungen", json={"seite": 2})).json()
    fremd = await klartext.get(f"{WEG}/{b['id']}")
    marke = (await klartext.get(f"{WEG}/{a['id']}")).headers["etag"]
    assert (await klartext.put(f"{WEG}/{a['id']}", content=fremd.content, headers={"If-Match": marke})).status_code == 422
    assert (await klartext.put(f"{WEG}/{a['id']}", content=b"<svg/>", headers={"If-Match": marke})).status_code == 422
    monkeypatch.setattr(settings, "eintragung_bis_mb", 0)
    r = await klartext.put(f"{WEG}/{a['id']}", content=fremd.content, headers={"If-Match": marke})
    assert r.status_code == 413 and "MB" in r.json()["detail"]


async def test_seitenbild(klartext, client, buch):
    r = await klartext.get(f"/api/v1/schreiben/seite/{buch}/1", params={"breite": 700})
    assert r.headers["content-type"] == "image/webp"
    assert (await klartext.get(f"/api/v1/schreiben/seite/{buch}/1", params={"breite": 700}, headers={"If-None-Match": r.headers["etag"]})).status_code == 304
    assert (await klartext.get(f"/api/v1/schreiben/seite/{buch}/9")).status_code == 404


async def test_zugang(client, client_ohne_auth, buch, monkeypatch):
    assert (await client.get(WEG)).status_code == 401                                               # ein Mensch ist keine App
    assert (await client_ohne_auth.get(WEG, headers={"Authorization": f"Bearer {FUNDUS_SCHLUESSEL}"})).status_code == 403
    monkeypatch.setattr(settings, "klartext_url", "")
    assert (await client.get(f"/api/books/{buch}/eintragungen")).json()["ausfuellen"] is False
    r = await client.post(f"/api/books/{buch}/eintragungen", json={"seite": 1})
    assert r.status_code == 409 and "Klartext" in r.json()["detail"]


async def test_verborgene_buecher_bleiben_verborgen(klartext, client, buch, test_db):
    """Die App sieht, was das erste Profil Verwaltung sieht: ein privates Buch eines anderen nicht."""
    await test_db.execute("INSERT INTO profil (id, name, rolle, sortierung) VALUES ('p-2', 'Zweite', 'verwaltung', 9)")
    await test_db.execute("INSERT INTO buch_privat (book_id, profil_id) VALUES (?, 'p-2')", (buch,))
    assert (await klartext.get(f"/api/v1/schreiben/seite/{buch}/1")).status_code == 404


async def test_ausfuellen_braucht_ein_pdf_und_die_seite(client, test_db, buch):
    epub = await buch_erstellen(test_db, hash="epub1", file_format="epub")
    assert (await client.post(f"/api/books/{epub}/eintragungen", json={"seite": 1})).status_code == 409
    assert (await client.post(f"/api/books/{buch}/eintragungen", json={"seite": 3})).status_code == 404


async def test_begleiter_bringt_blaetter_zurueck(client, klartext, buch, test_db, monkeypatch):
    e = (await client.post(f"/api/books/{buch}/eintragungen", json={"seite": 1})).json()
    abgelegt = {}

    async def begleiter_liste(knoten):
        return []

    async def setzen(knoten, rolle, zusatz, inhalt, art):
        abgelegt.update(rolle=rolle, inhalt=inhalt)
        return "b1"

    monkeypatch.setattr(begleiter.wolke, "begleiter", begleiter_liste)
    monkeypatch.setattr(begleiter.wolke, "begleiter_setzen", setzen)
    marken = await test_db.fetch_all("SELECT art FROM nachfuehren WHERE ziel = ?", (buch,))
    assert "blaetter" in {m["art"] for m in marken}
    assert await begleiter.schreiben("k1", buch, "ausfuellen1") > 0 and abgelegt["rolle"] == "eintragungen"

    pid = await verwaltung(test_db)
    await test_db.execute("DELETE FROM books WHERE id = ?", (buch,))
    assert await test_db.fetch_all("SELECT id FROM buch_eintragung") == []
    anderes = await buch_erstellen(test_db, hash="ausfuellen1b", title="Zahlen")
    assert await begleiter.einspielen(anderes, begleiter.lesen(abgelegt["inhalt"]), {pid: pid})
    [da] = await dienst.liste(pid, anderes)
    assert da.id == e["id"] and da.buch == anderes


async def test_lampe_klartext_zeigt_ob_es_sich_meldet(client, klartext, buch, monkeypatch):
    """Eine eigene Lampe unter den Verbindungen: grün nur, solange Klartext mit gültigem Schlüssel anfragt."""
    async def lampe():
        return next((v for v in (await client.get("/api/verbindungen")).json() if v["kennung"] == "klartext"), None)

    monkeypatch.setattr(kontakt, "_zuletzt", None)
    assert (await lampe())["stand"] == "warn"
    assert (await client.get(WEG)).status_code == 401                        # eine Sitzung ist kein App-Schlüssel und zählt nicht
    assert (await lampe())["stand"] == "warn"
    await klartext.get(WEG)
    assert await lampe() == {"kennung": "klartext", "name": "Klartext", "stand": "gut", "text": "füllt Buchseiten mit dem Stift aus"}
    monkeypatch.setattr(kontakt, "_zuletzt", kontakt._zuletzt - 600)
    assert await lampe() == {"kennung": "klartext", "name": "Klartext", "stand": "schlecht", "text": "meldet sich seit 10 Minuten nicht"}
    monkeypatch.setattr(settings, "klartext_url", "")
    assert await lampe() is None
