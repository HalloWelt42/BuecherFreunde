"""Fragen an ein Buch (BF-151): Antwort aus den Stellen mit Belegen, bleibt bis zum Löschen; Buch und Text erfunden."""

import asyncio

from backend.app.buchfragen import dienst
from backend.app.services import bedeutung
from backend.app.services.ki import ki
from tests.api.conftest import buch_erstellen

STELLEN = [{"buch_id": 0, "seite": 12, "gedruckt": "10", "auszug": "Der Leuchtturm stand auf dem Felsen.", "naehe": "sehr nah",
            "text": "Der Leuchtturm stand auf dem Felsen, und Erna zündete jeden Abend die Lampe an."},
           {"buch_id": 0, "seite": 40, "gedruckt": "", "auszug": "Im Winter kam das Schiff nicht.", "naehe": "verwandt",
            "text": "Im Winter kam das Schiff nicht, die Vorräte wurden knapp."}]


async def bis_fertig(client, nr: int) -> list[dict]:
    for _ in range(100):
        liste = (await client.get(f"/api/books/{nr}/fragen")).json()
        if all(f["stand"] != "laeuft" for f in liste):
            return liste
        await asyncio.sleep(0.02)
    raise AssertionError("Die Frage läuft noch")


async def test_frage_mit_belegen_bis_zum_loeschen(client, test_db, monkeypatch):
    nr = await buch_erstellen(test_db, hash="frage-1", title="Das Licht am Felsen", author="Erna Beispiel")
    gefragt: dict = {}

    async def suchen(frage, anzahl=20, buch=None, mit_text=False):
        gefragt.update(frage=frage, buch=buch, mit_text=mit_text)
        return {"verfuegbar": True, "grund": "", "treffer": STELLEN}

    async def antwort(system, nutzer, **art):
        gefragt["nutzer"] = nutzer
        return "Erna zündete jeden Abend die Lampe an [1]. "

    async def fuer(wunsch=""):
        return "probe-modell"

    monkeypatch.setattr(bedeutung, "suchen", suchen)
    monkeypatch.setattr(ki, "antwort", antwort)
    monkeypatch.setattr(ki, "fuer", fuer)

    r = await client.post(f"/api/books/{nr}/fragen", json={"frage": "Wer  macht das Licht an?"})
    assert r.status_code == 202 and r.json()["stand"] == "laeuft" and r.json()["frage"] == "Wer macht das Licht an?"
    [f] = await bis_fertig(client, nr)
    assert (f["stand"], f["antwort"], f["modell"]) == ("fertig", "Erna zündete jeden Abend die Lampe an [1].", "probe-modell")
    assert [(b["nr"], b["seite"], b["gedruckt"]) for b in f["belege"]] == [(1, 12, "10"), (2, 40, "")]
    assert gefragt["buch"] == nr and gefragt["mit_text"] and "[1] (Seite 10) Der Leuchtturm" in gefragt["nutzer"]
    assert "Buch: Das Licht am Felsen von Erna Beispiel" in gefragt["nutzer"]

    assert (await client.delete(f"/api/books/{nr}/fragen/{f['id']}")).status_code == 204
    assert (await client.get(f"/api/books/{nr}/fragen")).json() == []
    assert (await client.delete(f"/api/books/{nr}/fragen/{f['id']}")).status_code == 404


async def test_ohne_bedeutung_steht_der_grund_an_der_frage(client, test_db, monkeypatch):
    nr = await buch_erstellen(test_db, hash="frage-2", title="Leeres Heft")

    async def suchen(frage, anzahl=20, buch=None, mit_text=False):
        return {"verfuegbar": False, "grund": "Der Rechner für die Bedeutung schläft", "treffer": []}

    monkeypatch.setattr(bedeutung, "suchen", suchen)
    await client.post(f"/api/books/{nr}/fragen", json={"frage": "Worum geht es?"})
    [f] = await bis_fertig(client, nr)
    assert (f["stand"], f["grund"]) == ("fehler", "Der Rechner für die Bedeutung schläft")


async def test_frage_braucht_ein_buch_und_text(client, test_db):
    assert (await client.post("/api/books/999999/fragen", json={"frage": "Worum geht es?"})).status_code == 404
    nr = await buch_erstellen(test_db, hash="frage-3", title="Kurz")
    assert (await client.post(f"/api/books/{nr}/fragen", json={"frage": "?"})).status_code == 422


def test_stellentext_nennt_nummer_und_seite():
    text = dienst.stellentext("Was?", "Titel", "", [{"text": "Satz.", "gedruckt": "", "seite": None}])
    assert text == "Buch: Titel\nFrage: Was?\n\nStellen:\n[1] Satz."
