"""Textstellen in Klartext (HELF-685) über die Schnittstelle: Seite wählen, Zitat anhängen, in Markierungen suchen. Klartext ist eine
Attrappe mit seinen Wegen für Programme; alle Inhalte erfunden."""

import json
from urllib.parse import unquote

import httpx
import pytest
from httpx import ASGITransport, AsyncClient

from backend.app.core.config import settings
from backend.app.main import app
from backend.app.textstellen import klartext as anschluss
from tests.api.conftest import buch_erstellen, verwaltung
from tests.api.test_eintragungen_api import klartext  # noqa: F401 - die angemeldete App

SCHLUESSEL = "kt_erfunden"
WEG = "/api/v1/programme/"


class Attrappe:
    def __init__(self):
        self.seiten = {("nas:a", "Deichbau.md"): "# Deichbau\n\nErster Satz.\n", ("nas:a", "Küste/Wetter.md"): "", ("nas:b", "Vortrag.md"): "Alt"}
        self.namen = {"nas:a": "Notizen", "nas:b": "Projekte", "buecherfreunde:x": "Buchseiten"}
        self.dazwischen = 0
        self.erreichbar = True
        self.nimmt_an = True

    def transport(self):
        return httpx.MockTransport(self.antwort)

    def antwort(self, a: httpx.Request) -> httpx.Response:
        if not self.erreichbar:
            raise httpx.ConnectError("weg", request=a)
        if not self.nimmt_an or a.headers.get("authorization") != f"Bearer {SCHLUESSEL}":
            return httpx.Response(401, json={"meldung": "Diesen Schlüssel kennt Klartext nicht."})
        teile = [unquote(t) for t in a.url.raw_path.decode().split("?")[0].removeprefix(WEG).split("/")]
        if teile == ["bereiche"]:
            return httpx.Response(200, json=[{"id": i, "name": n, "speicher": i.split(":")[0]} for i, n in self.namen.items()])
        bereich, pfad = teile[1], a.url.params.get("pfad", "")
        assert not bereich.startswith("buecherfreunde")
        if teile[2] == "seiten" and a.method == "GET":
            return httpx.Response(200, json=[{"titel": p.split("/")[-1][:-3], "art": "seite", "datei": p} for b, p in self.seiten if b == bereich]
                                  + [{"titel": "Skizze", "art": "handschrift", "datei": "Skizze.handschrift.svg"}])
        daten = json.loads(a.content or b"{}")
        if a.method == "POST":
            if (bereich, daten["pfad"]) in self.seiten:
                return httpx.Response(409, json={"meldung": "Gibt es schon"})
            self.seiten[bereich, daten["pfad"]] = daten["text"]
            return httpx.Response(201, json={"bereich": bereich, "pfad": daten["pfad"], "fassung": "neu"})
        if (bereich, pfad) not in self.seiten:
            return httpx.Response(404, json={"meldung": "Diese Seite gibt es nicht mehr."})
        text = self.seiten[bereich, pfad]
        if a.method == "GET":
            return httpx.Response(200, json={"text": text, "fassung": text, "titel": pfad.split("/")[-1][:-3]})
        if self.dazwischen:                      # jemand schreibt gerade in dieselbe Seite
            self.dazwischen -= 1
            self.seiten[bereich, pfad] = text + f"Dazwischen {self.dazwischen}.\n"
        if daten["fassung"] != self.seiten[bereich, pfad]:
            return httpx.Response(409, json={"meldung": "Inzwischen geändert"})
        self.seiten[bereich, pfad] = daten["text"]
        return httpx.Response(200, json={"bereich": bereich, "pfad": pfad, "fassung": "x"})


@pytest.fixture
def notizen(monkeypatch, tmp_path):
    datei = tmp_path / "klartext.schluessel"
    datei.write_text(f"{SCHLUESSEL}\n")
    monkeypatch.setattr(settings, "klartext_url", "https://klartext.example.org/")
    monkeypatch.setattr(settings, "klartext_schluessel_datei", str(datei))
    a = Attrappe()
    monkeypatch.setattr(anschluss.klartext, "_transport", a.transport())
    monkeypatch.setattr(anschluss.klartext, "_client", None)
    monkeypatch.setattr(anschluss.klartext, "_liste", None)
    return a


@pytest.fixture
async def buch(test_db):
    return await buch_erstellen(test_db, hash="stellen1", title="Wolken über dem Deich", file_name="wolken.pdf", page_count=90)


def stelle(**mehr):
    return {"text": "Ein Deich ist nur so stark wie die Gras-\nnarbe, die ihn hält.", "stelle": "page:47", "bereich": "nas:a", "pfad": "Deichbau.md"} | mehr


HERKUNFT = {"Origin": "https://buecher.example.org"}
ZITAT = "> Ein Deich ist nur so stark wie die Grasnarbe, die ihn hält.\n>\n> [Wolken über dem Deich, Seite 47](https://buecher.example.org/book/{}/read?page=47)\n"


async def test_seite_waehlen_und_anhaengen(client, notizen, buch):
    weg = f"/api/books/{buch}/textstellen"
    assert (await client.get("/api/textstellen/stand")).json() == {"bereit": True}
    wahl = (await client.get(f"{weg}/seiten")).json()
    assert [s["titel"] for s in wahl["seiten"]] == ["Deichbau", "Vortrag", "Wetter"]
    assert wahl["neu"] == {"bereich": "nas:a", "bereich_name": "Notizen", "titel": "Wolken über dem Deich"}
    r = await client.post(weg, json=stelle(), headers=HERKUNFT)
    assert r.json() == {"titel": "Deichbau"}, r.text
    assert notizen.seiten["nas:a", "Deichbau.md"] == "# Deichbau\n\nErster Satz.\n\n" + ZITAT.format(buch)
    await client.post(weg, json=stelle(bereich="nas:b", pfad="Vortrag.md"), headers=HERKUNFT)
    wahl = (await client.get(f"{weg}/seiten")).json()                         # zuletzt benutzte zuerst, neue Seiten dort
    assert [s["titel"] for s in wahl["seiten"]] == ["Vortrag", "Deichbau", "Wetter"] and wahl["neu"]["bereich"] == "nas:b"
    assert [s["pfad"] for s in (await client.get(f"{weg}/seiten", params={"q": "WETTER notizen"})).json()["seiten"]] == ["Küste/Wetter.md"]


async def test_neue_seite_bekommt_freien_namen(client, notizen, buch):
    weg = f"/api/books/{buch}/textstellen"
    for name in ("Fundstücke", "Fundstücke 2"):
        assert (await client.post(weg, json=stelle(pfad="", titel="Fundstücke"), headers=HERKUNFT)).json() == {"titel": name}
        assert notizen.seiten["nas:a", f"{name}.md"] == ZITAT.format(buch)
    assert "Fundstücke 2" in [s["titel"] for s in (await client.get(f"{weg}/seiten")).json()["seiten"]]


async def test_gleichzeitiges_schreiben_verliert_nichts(client, notizen, buch):
    notizen.dazwischen = 2
    assert (await client.post(f"/api/books/{buch}/textstellen", json=stelle(), headers=HERKUNFT)).status_code == 200
    text = notizen.seiten["nas:a", "Deichbau.md"]
    assert "Dazwischen 1." in text and "Dazwischen 0." in text and text.count("> Ein Deich") == 1


async def test_fehler_nennen_die_folge(client, notizen, buch):
    weg = f"/api/books/{buch}/textstellen"
    assert (await client.post(weg, json=stelle(pfad="Fort.md"))).status_code == 404
    notizen.nimmt_an = False
    r = await client.post(weg, json=stelle())
    assert r.status_code == 503 and "nimmt den Zugang" in r.json()["detail"] and "nichts geändert" in r.json()["detail"]
    lampe = next(v for v in (await client.get("/api/verbindungen")).json() if v["kennung"] == "textstellen")
    assert lampe["stand"] == "schlecht"
    notizen.nimmt_an, notizen.erreichbar = True, False
    assert "antwortet nicht" in (await client.post(weg, json=stelle())).json()["detail"]
    notizen.erreichbar = True
    lampe = next(v for v in (await client.get("/api/verbindungen")).json() if v["kennung"] == "textstellen")
    assert lampe["stand"] == "gut"


async def test_ohne_schluessel_keine_taste(client, buch, monkeypatch):
    monkeypatch.setattr(settings, "klartext_url", "https://klartext.example.org")
    assert (await client.get("/api/textstellen/stand")).json() == {"bereit": False}
    assert (await client.post(f"/api/books/{buch}/textstellen", json=stelle())).status_code == 409
    assert not [v for v in (await client.get("/api/verbindungen")).json() if v["kennung"] == "textstellen"]


async def test_klartext_sucht_in_markierungen(client, klartext, buch, test_db):  # noqa: F811
    async def markiere(**mehr):
        return (await client.post(f"/api/books/{buch}/highlights", json={"cfi_range": "page:47"} | mehr)).json()["id"]

    await markiere(text_snippet="Übung macht den Deich-\nbauer.", label_note="Für den Vortrag", color="#66BB6A")
    await markiere(text_snippet="Schafe treten den Boden fest.", cfi_range="percent:61.8")
    await markiere(text_snippet="")
    weg = "/api/v1/schreiben/textstellen"
    alle = (await klartext.get(weg)).json()
    assert [t["ort"] for t in alle] == ["62 %", "Seite 47"]
    [t] = (await klartext.get(weg, params={"q": "übung VORTRAG wolken"})).json()
    assert t["text"] == "Übung macht den Deichbauer." and t["weg"] == f"/book/{buch}/read?page=47" and t["farbe"] == "#66BB6A"
    assert (await klartext.get(weg, params={"q": "Schnee"})).json() == []
    assert (await client.get(weg)).status_code == 401                         # nur mit App-Schlüssel
    pid = await verwaltung(test_db)
    await test_db.execute("INSERT INTO profil (id, name, rolle, sortierung) VALUES ('p2', 'Mia', 'erwachsen', 9)")
    await test_db.execute("INSERT INTO buch_privat (profil_id, book_id) VALUES ('p2', ?)", (buch,))
    assert pid and (await klartext.get(weg)).json() == []                     # ein privates Buch eines anderen Profils
