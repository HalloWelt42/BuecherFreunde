"""Nachschlagen: fremdes HTML kommt nie durch, Verweise führen an die Stelle, ohne Anschluss sagt es die App."""

import httpx
import pytest

from backend.app.core.config import settings
from backend.app.services import lexikon_nachschlag, nachschlagen

BUCH = "lexikon_de_2026"


def anschliessen(monkeypatch, modul, einstellung: str, antwort) -> None:
    monkeypatch.setattr(settings, einstellung, "https://dienst.test")
    monkeypatch.setattr(modul.dienst, "_client", httpx.AsyncClient(base_url="https://dienst.test", transport=httpx.MockTransport(antwort)))
    monkeypatch.setattr(lexikon_nachschlag, "_buecher", {BUCH: "Lexikon"})


def test_artikel_wird_auf_text_gekuerzt():
    html = ('<div onclick="x()"><p>Das <b>Dateisystem</b> <a href="/lesen/lexikon_de_2026/Datentr%C3%A4ger#Arten" class="wl">Datenträger</a> '
            '<a href="javascript:alert(1)">böse</a><script>alert(1)</script><img src=x onerror=alert(1)></p><h2 id="Arten" style="x">Arten</h2>'
            '<!-- geheim --><table><tr><td>weg</td></tr></table><ul><li>eins</li></ul></div>')
    aus = lexikon_nachschlag.lesbar(html, BUCH)
    assert aus == ('<p>Das <b>Dateisystem</b> <a data-pfad="Datenträger" href="#">Datenträger</a> böse</p><h2 id="ns-Arten">Arten</h2><ul><li>eins</li></ul>')


@pytest.mark.asyncio
async def test_suche_stellt_den_genauen_titel_voran(client, auth_headers, monkeypatch):
    def antwort(r: httpx.Request) -> httpx.Response:
        if r.url.path.endswith("/vorschlaege"):
            return httpx.Response(200, json=[{"buch": BUCH, "pfad": "Baumhaus", "titel": "Baumhaus", "weiterleitung": "", "kurztext": "", "bild": ""},
                                             {"buch": BUCH, "pfad": "B", "titel": "Baum", "weiterleitung": "Baum_(Pflanze)#Wuchs", "kurztext": "", "bild": ""}])
        return httpx.Response(200, json={"treffer": [{"buch": BUCH, "pfad": "Baum_(Pflanze)", "titel": "Baum (Pflanze)", "ausschnitt": "Ein <em>Baum</em> ist", "anker": "", "bild": "/api/v1/inhalt/medien/lexikon_de_2026/b.jpg"}]})

    anschliessen(monkeypatch, lexikon_nachschlag, "nachschlag_url", antwort)
    t = (await client.get("/api/nachschlag/suche", params={"q": "Baum"}, headers=auth_headers)).json()
    assert [x["titel"] for x in t] == ["Baum", "Baumhaus"]
    assert t[0] == {"buch": BUCH, "buchtitel": "Lexikon", "pfad": "Baum_(Pflanze)", "titel": "Baum", "auszug": "Ein Baum ist", "anker": "Wuchs", "bild": ""}


@pytest.mark.asyncio
async def test_artikel_nennt_die_stelle_in_der_anwendung(client, auth_headers, monkeypatch):
    daten = {"buch": BUCH, "pfad": "Baum (Pflanze)", "titel": "Baum", "html": "<p>Text</p>", "einleitung": "", "abschnitte": [{"anker": "Wuchs", "titel": "Wuchs", "ebene": 2}, {"anker": "x", "titel": "x", "ebene": 3}], "bild": ""}
    anschliessen(monkeypatch, lexikon_nachschlag, "nachschlag_url", lambda r: httpx.Response(200, json=daten))
    a = (await client.get("/api/nachschlag/artikel", params={"buch": BUCH, "pfad": "Baum (Pflanze)", "q": "Baum", "anker": "Wuchs"}, headers=auth_headers)).json()
    assert a["adresse"] == "https://dienst.test/lesen/lexikon_de_2026/Baum%20%28Pflanze%29?frage=Baum&anker=Wuchs"
    assert a["abschnitte"] == [{"anker": "Wuchs", "titel": "Wuchs"}]


@pytest.mark.asyncio
async def test_bild_nur_als_bild(client, auth_headers, monkeypatch):
    anschliessen(monkeypatch, lexikon_nachschlag, "nachschlag_url", lambda r: httpx.Response(200, content=b"<html>", headers={"content-type": "text/html"}))
    assert (await client.get("/api/nachschlag/bild/x/y.jpg", headers=auth_headers)).status_code == 404


@pytest.mark.asyncio
async def test_ohne_anschluss_sagt_es_die_app(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "nachschlag_url", "")
    monkeypatch.setattr(settings, "wikipedia_enabled", False)
    monkeypatch.setattr(lexikon_nachschlag.dienst, "_client", None)
    monkeypatch.setattr(lexikon_nachschlag, "_buecher", {})
    assert nachschlagen.lexikon() is None
    assert (await client.get("/api/nachschlag/suche", params={"q": "x"}, headers=auth_headers)).status_code == 503
