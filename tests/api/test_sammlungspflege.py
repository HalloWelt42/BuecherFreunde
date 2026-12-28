"""BF-129: Angaben einer Sammlung prüfen. Die Vorschläge der Regeln, fremde Bücher heraus, Übernehmen nur des Angehakten."""

from backend.app.quellen import reihenwiki as reihenwiki_
from tests.api.conftest import buch_erstellen, sammlung_erstellen
from tests.quellen_netz import antwort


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


async def test_wiki_der_reihe(client, auth_headers, test_db, netz):
    from backend.app.sammlungspflege.wikiabgleich import wikiabgleich

    s = await sammlung_erstellen(test_db, name="Sternenfahrer")
    a = await _heft(test_db, s, 1, "Das Tor der tausnd Monde", "Unbekannt", "12 - Das Tor.epub", "12", "de")
    b = await _heft(test_db, s, 2, "Ganz anderes Heft", "Unbekannt", "14 - Anders.epub", "14", "de")
    assert (await client.post(f"/api/collections/{s}/pflege/wiki/abgleichen", headers=auth_headers)).status_code == 409   # noch kein Wiki
    r = await client.put(f"/api/collections/{s}/pflege/wiki", headers=auth_headers, json={"adresse": "https://wiki.example/wiki/", "seite": "SF{band}"})
    assert r.status_code == 200 and r.json()["einstellung"]["titel_feld"] == "Titel", r.text
    assert (await client.put(f"/api/collections/{s}/pflege/wiki", headers=auth_headers, json={"adresse": "https://wiki.example/", "seite": "SF"})).status_code == 422

    seiten = {"SF12": "{{Heft\n|Titel = Das Tor der tausend Monde\n|Autor = [[Erna Beispiel]]\n}}", "SF14": "{{Heft\n|Titel = Die Rückkehr\n|Autor = [[Otto Muster]]\n}}"}

    def wiki(an):
        if an.adresse.endswith("/robots.txt"):
            return antwort("User-agent: *\nCrawl-delay: 20\n")
        seite = an.adresse.rsplit("/", 1)[1]
        return antwort(seiten[seite]) if seite in seiten else antwort(status=404)

    netz.setze("wiki.example", wiki)
    r = await client.post(f"/api/collections/{s}/pflege/wiki/abgleichen", headers=auth_headers)
    assert r.status_code == 200, r.text
    await wikiabgleich.warten()
    stand = (await client.get(f"/api/collections/{s}/pflege/wiki", headers=auth_headers)).json()
    assert (stand["gesamt"], stand["fertig"], stand["fehlt"]) == (3, 2, 1)                 # 12 bis 14, die 13 hat keine Seite
    assert wikiabgleich._abstaende["https://wiki.example/wiki/"] == 20                      # die robots.txt verlangt mehr als eingestellt

    v = {x["buch_id"]: x for x in (await client.get(f"/api/collections/{s}/pflege", headers=auth_headers)).json()["vorschlaege"]}
    neu_a = {x["feld"]: (x["neu"], x["herkunft"]) for x in v[a]["aenderungen"]}
    assert neu_a == {"titel": ("Das Tor der tausend Monde", "quelle"), "autor": ("Erna Beispiel", "quelle")}
    assert v[b]["zweifel"] == ['Laut Wiki der Reihe heißt Band 14 "Die Rückkehr"']           # ganz anderer Titel: nur ansehen
    assert {x["feld"]: x["neu"] for x in v[b]["aenderungen"]} == {"autor": "Otto Muster"}

    assert (await client.put(f"/api/collections/{s}/pflege/wiki", headers=auth_headers, json=None)).json()["einstellung"] is None
    assert await test_db.fetch_one("SELECT 1 AS da FROM reihe_band WHERE sammlung_id = ?", (s,)) is None
    await wikiabgleich.stoppen()


async def test_eine_abgewiesene_seite_haelt_die_anderen_nicht_auf(client, auth_headers, test_db, netz, monkeypatch):
    """BF-160: 403 für eine einzelne Seite: erst alle anderen Bände, dann noch einmal, dann steht der Band als nicht gelesen da."""
    from backend.app.sammlungspflege import wikiabgleich as modul

    s = await sammlung_erstellen(test_db, name="Sternenfahrer")
    await _heft(test_db, s, 1, "Eins", "Unbekannt", "12 - Eins.epub", "12", "de")
    await _heft(test_db, s, 2, "Drei", "Unbekannt", "14 - Drei.epub", "14", "de")
    await client.put(f"/api/collections/{s}/pflege/wiki", headers=auth_headers, json={"adresse": "https://wiki.example/wiki/", "seite": "SF{band}"})
    gefragt = []

    def wiki(an):
        seite = an.adresse.rsplit("/", 1)[1]
        if seite == "robots.txt":
            return antwort(status=404)
        gefragt.append(seite)
        return antwort("Anmeldung erforderlich", status=403) if seite == "SF12" else antwort(f"{{{{Heft\n|Titel = Heft {seite}\n}}}}")

    async def pause_vorbei(self, f):
        assert "weist die Anfrage ab" in f.grund and f.bis
        await test_db.execute("UPDATE quelle_stand SET pause_bis = NULL")
        await test_db.commit()

    netz.setze("wiki.example", wiki)
    monkeypatch.setattr(modul.Wikiabgleich, "_abwarten", pause_vorbei)
    await client.post(f"/api/collections/{s}/pflege/wiki/abgleichen", headers=auth_headers)
    await modul.wikiabgleich.warten()
    assert gefragt == ["SF12", "SF13", "SF14", "SF12"]
    stand = (await client.get(f"/api/collections/{s}/pflege/wiki", headers=auth_headers)).json()
    assert (stand["gesamt"], stand["fertig"], stand["fehler"], stand["laeuft"]) == (3, 2, 1, False)
    assert (await test_db.fetch_one("SELECT stand, grund FROM reihe_wiki_band WHERE nummer = 12")) == {"stand": "fehler", "grund": modul.ABGEWIESEN}
    await modul.wikiabgleich.stoppen()


async def test_band_folgt_der_weiterleitung(netz, test_db):
    seiten = {"/wiki/Quelle:SF12": "#WEITERLEITUNG [[Das Tor der tausend Monde]]", "/wiki/Das_Tor_der_tausend_Monde": "{{Heft\n|Titel = Das Tor der tausend Monde\n|Autor = [[Erna Beispiel]]\n}}"}
    netz.setze("wiki.example", lambda a: antwort(seiten[a.adresse.split("wiki.example")[1]]) if a.adresse.split("wiki.example")[1] in seiten else antwort(status=404))
    a = await reihenwiki_.band("https://wiki.example/wiki/", "Quelle:SF{band}", 12, "Titel", "Autor", 5)
    assert a is not None and a.seite == "Das Tor der tausend Monde" and a.titel == "Das Tor der tausend Monde"
    assert all(dict(x.felder) == {"action": "raw"} for x in netz.anfragen)
    assert await reihenwiki_.band("https://wiki.example/wiki/", "Quelle:SF{band}", 13, "Titel", "Autor", 5) is None


async def test_nach_der_pflege_bleibt_alles_drin(client, auth_headers, test_db):
    """Gepflegte Hefte tragen die Nummer nur noch im Band und im Dateinamen; das macht sie nicht fremd."""
    s = await sammlung_erstellen(test_db, name="Sternenfahrer")
    await _heft(test_db, s, 1, "Die Welt der tausend Monde", "Erna Beispiel", "2550 - Die Welt.epub", "2550", "de")
    await _heft(test_db, s, 2, "Reise in die Leere", "", "2533 - Reise in die Leere.epub", "2533", "de")
    await _heft(test_db, s, 3, "Ein fremder Roman", "Otto Muster", "2009 - Ein fremder Roman.epub", "", "de")
    v = (await client.get(f"/api/collections/{s}/pflege", headers=auth_headers)).json()["vorschlaege"]
    assert [x["titel"] for x in v if x["heraus"]] == ["Ein fremder Roman"]


async def test_titel_mit_der_ki_glaetten(client, auth_headers, test_db, monkeypatch):
    import json as json_
    from backend.app.sammlungspflege import kititel as modul

    async def antwort(_system, nutzer, *_a, **_k):
        return {"titel": [{"nr": x["nr"], "titel": x["titel"].replace("Gluecks", "Glücks").replace("Des", "des")} for x in json_.loads(nutzer)]}

    monkeypatch.setattr(modul.ki, "json_antwort", antwort)
    monkeypatch.setattr(modul.settings, "einordnen_abstand_s", 0)
    s = await sammlung_erstellen(test_db, name="Sternenfahrer")
    a = await _heft(test_db, s, 1, "Garten Des Gluecks", "Erna Beispiel", "3 - Zeit.epub", "3", "de")
    b = await _heft(test_db, s, 2, "Ein heller Morgen", "Erna Beispiel", "4 - Morgen.epub", "4", "de")
    r = await client.post(f"/api/collections/{s}/pflege/ki/glaetten", headers=auth_headers)
    assert r.status_code == 200, r.text
    await modul.kititel.warten()
    assert (await client.get(f"/api/collections/{s}/pflege/ki", headers=auth_headers)).json()["fertig"] == 2
    v = {x["buch_id"]: x for x in (await client.get(f"/api/collections/{s}/pflege", headers=auth_headers)).json()["vorschlaege"]}
    assert [(x["feld"], x["neu"], x["herkunft"]) for x in v[a]["aenderungen"]] == [("titel", "Garten des Glücks", "ki")]
    assert b not in v                                                                    # unverändert: kein Vorschlag
    await test_db.execute("UPDATE books SET title = 'Von Hand' WHERE id = ?", (a,))
    await test_db.commit()
    v = {x["buch_id"] for x in (await client.get(f"/api/collections/{s}/pflege", headers=auth_headers)).json()["vorschlaege"]}
    assert a not in v                                                                    # die KI sah einen anderen Titel
    await modul.kititel.stoppen()
