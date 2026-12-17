"""Themen-Sammlungen (BF-153): Fachtexte, die keine Bücher sind, nach Thema in "Computertechnik | ...". Alle Titel erfunden."""

import json
import re

import httpx
import pytest

from backend.app.core import einstellungen
from backend.app.core.config import settings
from backend.app.services.storage import save_fulltext
from backend.app.themen import lauf, regeln
from backend.app.themen.lauf import themenlauf
from tests.api.conftest import buch_erstellen
from tests.api.test_ausfuehren import chat_antwort, leitstelle  # noqa: F401 - Attrappe der Leitstelle

ZEILE = re.compile(r"^(\d+)\. Titel: (.*?) \|", re.M)


@pytest.fixture
def ki_themen(tmp_path, leitstelle, monkeypatch):  # noqa: F811
    for ort in ("storage_dir", "umschlaege_dir"):
        monkeypatch.setattr(settings, ort, tmp_path / ort)
    modelle = leitstelle.antwort
    leitstelle.themen = {}

    async def antwort(r: httpx.Request) -> httpx.Response:
        if r.url.path == "/v1/models":
            return modelle(r)
        text = json.loads(r.content)["messages"][1]["content"]
        return chat_antwort(json.dumps({"werke": [{"nummer": int(n), "thema": leitstelle.themen.get(t, "keins")} for n, t in ZEILE.findall(text)]}))

    leitstelle.antwort = antwort
    yield leitstelle


async def werk(test_db, hash_, titel, text="", **spalten) -> int:
    b = await buch_erstellen(test_db, hash=hash_, title=titel, isbn=spalten.pop("isbn", ""), page_count=spalten.pop("page_count", 12))
    spalten = {"typ": "dokument", **spalten}
    await test_db.execute(f"UPDATE books SET {', '.join(f'{k} = ?' for k in spalten)} WHERE id = ?", (*spalten.values(), b))
    await test_db.commit()
    if text:
        save_fulltext(hash_, text)
    return b


async def sammlung(test_db, b: int) -> str | None:
    z = await test_db.fetch_one("SELECT c.name FROM books b LEFT JOIN collections c ON c.id = b.sammlung_id WHERE b.id = ?", (b,))
    return z["name"]


async def test_vorschlag_dann_uebernehmen_dann_automatisch(client, test_db, ki_themen):
    ki_themen.themen = {"Cache-Kohärenz im Mehrkern": "prozessoren", "Grafikpipeline erklärt": "grafik"}
    cpu = await werk(test_db, "t1", "Cache-Kohärenz im Mehrkern", "Kerne teilen sich den Speicher.")
    gpu = await werk(test_db, "t2", "Grafikpipeline erklärt", "Vertex und Pixel.")
    roman = await werk(test_db, "t3", "Der Nebel über dem See", "Es war einmal.")
    buch = await werk(test_db, "t4", "Spät gefundene Nummer", "Vorwort\f" * 50 + "ISBN 978-3-16-148410-0")
    epub = await werk(test_db, "t5", "Cache-Kohärenz im Mehrkern 2", file_format="epub")
    await themenlauf.beginnen()
    await themenlauf.warten()
    s = (await client.get("/api/themen")).json()
    zahl = {t["schluessel"]: t["vorgeschlagen"] for t in s["themen"]}
    assert (zahl["prozessoren"], zahl["grafik"], s["keins"], s["mit_isbn"], s["offen"]) == (1, 1, 1, 1, 0)
    assert await sammlung(test_db, cpu) is None                     # erst ein Vorschlag
    assert (await test_db.fetch_one("SELECT COUNT(*) AS n FROM thema_urteil WHERE buch_id = ?", (epub,)))["n"] == 0

    r = (await client.post("/api/themen/uebernehmen")).json()
    assert r["uebernommen"] == 2 and r["stand"]["automatisch"]
    assert await sammlung(test_db, cpu) == "Computertechnik | Prozessoren und Rechnerarchitektur"
    assert await sammlung(test_db, gpu) == "Computertechnik | Grafik und GPU"
    assert await sammlung(test_db, roman) is None and await sammlung(test_db, buch) is None

    ki_themen.themen["Folien Teil 1"] = "grafik"                  # schon in einer Reihe: bleibt dort und zählt nicht als offen
    reihe = await werk(test_db, "t7", "Folien Teil 1", "Kerne.")
    c = await test_db.execute("INSERT INTO collections (name, color) VALUES ('Folienreihe', '#000000')")
    await test_db.execute("UPDATE books SET sammlung_id = ? WHERE id = ?", (c.lastrowid, reihe))
    await test_db.execute("INSERT INTO thema_urteil (buch_id, thema, stand, fassung) VALUES (?, 'grafik', 'vorschlag', ?)", (reihe, regeln.themenliste().fassung))
    await test_db.commit()
    s = (await client.get("/api/themen")).json()
    assert sum(t["vorgeschlagen"] for t in s["themen"]) == 0

    ki_themen.themen["Neues Datenblatt"] = "elektronik"            # neues Material kommt gleich in seine Sammlung
    neu = await werk(test_db, "t6", "Neues Datenblatt", "Pinbelegung.")
    await themenlauf.anstossen()
    await themenlauf.warten()
    assert await sammlung(test_db, neu) == "Computertechnik | Elektronik"


async def test_nur_dokumente_ohne_isbn_und_ohne_sammlung(test_db):
    liste = regeln.themenliste()
    wo, werte = regeln.kandidaten_sql(liste)
    await werk(test_db, "k1", "Mit ISBN", isbn="9783161484100")
    await werk(test_db, "k2", "Ein Buch", typ="")
    ok = await werk(test_db, "k3", "Ein Papier")
    ids = [z["id"] for z in await test_db.fetch_all(f"SELECT b.id FROM books b WHERE {wo}", werte)]
    assert ids == [ok]


def test_isbn_tief_im_text():
    assert regeln.isbn_im_text("x\f" * 300 + "ISBN 978-3-16-148410-0", 301) == "9783161484100"
    assert regeln.isbn_im_text("keine Nummer", 1) == ""


async def test_automatisch_abschaltbar(client, test_db):
    assert (await client.put("/api/themen/automatisch", json={"an": True})).json()["automatisch"]
    assert await einstellungen.lesen(lauf.AUTOMATISCH) == "1"
    assert not (await client.put("/api/themen/automatisch", json={"an": False})).json()["automatisch"]
