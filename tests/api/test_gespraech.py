"""Gespräch über ein Buch oder eine Stelle (BF-158): die KI der Leitstelle antwortet als Strom, aus Stellen der eigenen Bücher
mit Belegen; Bücher und Texte erfunden."""

import json

import pytest
from appkern.leitstelle import Ende, Stueck, Wartet

from backend.app.familie import sichtbar
from backend.app.services import bedeutung, gespraech
from backend.app.services.ki import Ki, KiFehler, ki
from tests.api.conftest import buch_erstellen


@pytest.fixture
def anlage(monkeypatch):
    """Leitstelle und Suche nach Bedeutung als Attrappen; `gefragt` hält fest, was sie zu sehen bekamen."""
    class Anlage:
        gefragt: dict = {}
        treffer: list[dict] = []
        grund = ""
        ereignisse: list = [Stueck(text="Erna zündete "), Stueck(text="die Lampe an [2]."), Ende(ende="stop")]
        fehler: KiFehler | None = None

    a = Anlage()
    a.gefragt = {}

    async def suchen(frage, anzahl=20, buch=None, mit_text=False):
        a.gefragt.update(suche=frage, buch=buch, mit_text=mit_text)
        return {"verfuegbar": not a.grund, "grund": a.grund, "treffer": a.treffer}

    async def strom(nachrichten, **art):
        a.gefragt.update(nachrichten=[(n.rolle, n.inhalt) for n in nachrichten], art=art)
        if a.fehler:
            raise a.fehler
        for e in a.ereignisse:
            yield e

    monkeypatch.setattr(bedeutung, "suchen", suchen)
    monkeypatch.setattr(ki, "strom", strom)
    monkeypatch.setattr(Ki, "bereit", property(lambda _: True))
    return a


def treffer(buch: int, titel: str, seite: int, text: str, gedruckt: str = "", format: str = "pdf") -> dict:
    return {"buch_id": buch, "titel": titel, "seite": seite, "gedruckt": gedruckt, "auszug": text, "naehe": "sehr nah", "text": text, "stelle": text[:80], "format": format}


async def frage(client, **koerper) -> list[dict]:
    r = await client.post("/api/gespraech", json=koerper)
    assert r.status_code == 200, r.text
    return [json.loads(z) for z in r.text.splitlines()]


async def test_antwort_aus_dem_buch_nennt_nur_genannte_belege(client, test_db, anlage):
    nr = await buch_erstellen(test_db, hash="gespraech-1", title="Das Licht am Felsen", author="Erna Beispiel")
    anlage.treffer = [treffer(nr, "Das Licht am Felsen", 9, "Der Felsen war steil."), treffer(nr, "Das Licht am Felsen", 12, "Erna zündete die Lampe an.", "10")]
    zeilen = await frage(client, frage="Wer macht das Licht an?", stelle={"buch": nr})
    assert [z["art"] for z in zeilen] == ["stand", "stand", "text", "text", "ende"]
    assert [z["text"] for z in zeilen[:2]] == ["Sucht in den Büchern", "Denkt nach"]
    assert "".join(z["text"] for z in zeilen if z["art"] == "text") == "Erna zündete die Lampe an [2]."
    assert zeilen[-1] == {"art": "ende", "fehler": "", "hinweis": "", "belege": [{"nummer": 2, "buch": nr, "titel": "Das Licht am Felsen", "seite": 12, "gedruckt": "10",
                                                                                  "stelle": "Erna zündete die Lampe an.", "format": "pdf"}]}
    assert (anlage.gefragt["buch"], anlage.gefragt["mit_text"]) == (nr, True)
    rolle, text = anlage.gefragt["nachrichten"][-1]
    assert rolle == "user" and 'Buch: "Das Licht am Felsen" von Erna Beispiel' in text and '[2] "Das Licht am Felsen", Seite 10: Erna zündete die Lampe an.' in text
    assert anlage.gefragt["nachrichten"][0][0] == "system" and anlage.gefragt["art"]["max_tokens"] == 1500


async def test_epub_nennt_der_ki_keine_seite(client, test_db, anlage):
    nr = await buch_erstellen(test_db, hash="gespraech-epub", title="Das Licht am Felsen", author="Erna Beispiel", file_format="epub")
    anlage.treffer = [treffer(nr, "Das Licht am Felsen", 1, "Der Felsen war steil.", format="epub"), treffer(nr, "Das Licht am Felsen", 1, "Erna zündete die Lampe an.", format="epub")]
    zeilen = await frage(client, frage="Wer macht das Licht an?", stelle={"buch": nr})
    assert "Seite" not in anlage.gefragt["nachrichten"][-1][1]
    assert [(b["stelle"], b["format"]) for b in zeilen[-1]["belege"]] == [("Erna zündete die Lampe an.", "epub")]


async def test_schnelle_antwort_nur_aus_der_stelle(client, anlage):
    zeilen = await frage(client, frage="", stelle={"text": "Zeile eins\nZeile zwei"}, quelle="stelle")
    assert "suche" not in anlage.gefragt and zeilen[0] == {"art": "stand", "text": "Denkt nach"}
    assert anlage.gefragt["nachrichten"][-1][1] == "Gewählte Stelle:\n> Zeile eins\n> Zeile zwei\n\nFrage: Erkläre mir diese Stelle."


async def test_alle_buecher_und_der_verlauf_gehen_mit(client, test_db, anlage):
    nr = await buch_erstellen(test_db, hash="gespraech-2", title="Winter im Hafen")
    anlage.treffer = [treffer(nr, "Winter im Hafen", 3, "Das Schiff kam nicht.")]
    await frage(client, frage="Und warum?", stelle={"buch": nr}, quelle="buecher", verlauf=[{"frage": "Kam das Schiff?", "stelle": "", "antwort": "Nein [1]."}])
    assert anlage.gefragt["buch"] is None and anlage.gefragt["suche"] == "Kam das Schiff? Und warum?"
    assert anlage.gefragt["nachrichten"][1:3] == [("user", "Kam das Schiff?"), ("assistant", "Nein .")]


async def test_verborgene_buecher_kommen_nie_vor(client, test_db, anlage, monkeypatch):
    nr = await buch_erstellen(test_db, hash="gespraech-3", title="Geheimes Tagebuch")
    anlage.treffer = [treffer(nr, "Geheimes Tagebuch", 1, "Niemand darf das lesen.")]

    async def nichts(sicht, buecher):
        return []

    monkeypatch.setattr(sichtbar, "nur_sichtbare", nichts)
    zeilen = await frage(client, frage="Was ist geheim?", quelle="buecher")
    assert zeilen[-1]["fehler"] == "In den Büchern fand sich keine Stelle dazu" and "nachrichten" not in anlage.gefragt


async def test_verborgenes_buch_ist_nicht_da(client, anlage, monkeypatch):
    async def nein(sicht, buch):
        return False

    monkeypatch.setattr(sichtbar, "sieht", nein)
    assert (await client.post("/api/gespraech", json={"frage": "x", "stelle": {"buch": 1}})).status_code == 404


async def test_ohne_suche_antwortet_er_aus_der_stelle_und_sagt_es(client, anlage):
    anlage.grund = "Der Rechner für die Bedeutung schläft"
    zeilen = await frage(client, frage="Was heißt das?", stelle={"text": "Ein Satz."})
    assert zeilen[-1]["fehler"] == "" and zeilen[-1]["hinweis"] == anlage.grund
    zeilen = await frage(client, frage="Worum geht es?")
    assert zeilen[-1]["fehler"] == anlage.grund and not [z for z in zeilen if z["art"] == "text"]


async def test_warten_abbruch_und_laengengrenze(client, anlage):
    anlage.ereignisse = [Wartet(grund="ein anderer Auftrag läuft"), Stueck(text="Halb"), Ende(ende="length")]
    zeilen = await frage(client, stelle={"text": "Satz"}, quelle="stelle")
    assert zeilen[1] == {"art": "stand", "text": "Wartet: ein anderer Auftrag läuft"} and "Längengrenze" in zeilen[-1]["hinweis"]
    anlage.ereignisse = [Stueck(text="Halb"), Ende(abgebrochen=True)]
    assert (await frage(client, stelle={"text": "Satz"}, quelle="stelle"))[-1]["fehler"] == "In der Leitstelle abgebrochen"
    anlage.ereignisse = [Ende(ende="stop")]
    assert "keine Antwort" in (await frage(client, stelle={"text": "Satz"}, quelle="stelle"))[-1]["fehler"]
    anlage.fehler = KiFehler("Die Leitstelle ist gerade nicht erreichbar", "weg")
    assert (await frage(client, stelle={"text": "Satz"}, quelle="stelle"))[-1]["fehler"] == "Die Leitstelle ist gerade nicht erreichbar"


async def test_ohne_leitstelle_sagt_es_die_app(client, monkeypatch):
    monkeypatch.setattr(Ki, "bereit", property(lambda _: False))
    r = await client.post("/api/gespraech", json={"frage": "x"})
    assert r.status_code == 503 and r.json()["detail"] == "Keine Leitstelle eingetragen"


def test_verlauf_ist_begrenzt(monkeypatch):
    monkeypatch.setattr(gespraech.settings, "gespraech_runden", 2)
    runden = [gespraech.Runde(frage=f"Frage {n}", antwort=f"Antwort {n}") for n in range(5)]
    assert [n.inhalt for n in gespraech._verlauf(runden)] == ["Frage 3", "Antwort 3", "Frage 4", "Antwort 4"]
