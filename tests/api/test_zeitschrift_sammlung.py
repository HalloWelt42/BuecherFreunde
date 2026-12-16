"""BF-131: Eine Sammlung als Zeitschrift mit Folge; Hefte mit Jahrgang und Nummer stehen in Ausgabenfolge."""

from tests.api.conftest import buch_erstellen


async def test_zeitschrift_anlegen_und_ordnen(client, auth_headers, test_db):
    r = await client.post("/api/collections", headers=auth_headers,
                          json={"name": "Testheft", "art": "zeitschrift", "folge": {"hefte_je_jahr": 12, "ab_jahr": 2024}})
    assert r.status_code == 200, r.text
    s = r.json()
    assert (s["art"], s["hefte_je_jahr"], s["ab_jahr"], s["bis_jahr"]) == ("zeitschrift", 12, 2024, None)
    ids = []
    for nr, (jahr, ausgabe, sonder) in enumerate([(2025, 2, False), (2024, 11, False), (2025, None, True), (2025, 1, False)]):
        b = await buch_erstellen(test_db, hash=f"z{nr}", title=f"Heft {nr}")
        r = await client.patch(f"/api/books/{b}", headers=auth_headers,
                               json={"sammlung_id": s["id"], "ausgabe_jahr": jahr, "ausgabe_nr": ausgabe, "sonderheft": sonder})
        assert r.status_code == 200, r.text
        assert (r.json()["ausgabe_jahr"], r.json()["ausgabe_nr"], r.json()["sonderheft"]) == (jahr, ausgabe, sonder)
        ids.append(b)
    r = await client.get(f"/api/collections/{s['id']}", headers=auth_headers)
    assert [b["id"] for b in r.json()["books"]] == [ids[1], ids[3], ids[0], ids[2]]
    r = await client.patch(f"/api/collections/{s['id']}", headers=auth_headers, json={"ohne_folge": True})
    assert r.json()["hefte_je_jahr"] is None


async def test_folge_rueckwaerts_abgelehnt(client, auth_headers):
    r = await client.post("/api/collections", headers=auth_headers,
                          json={"name": "X", "art": "zeitschrift", "folge": {"hefte_je_jahr": 12, "ab_jahr": 2024, "bis_jahr": 2020}})
    assert r.status_code == 422


async def test_hefte_einordnen(client, auth_headers, test_db):
    from backend.app.zeitschrift.einordnen import einordnen
    a = await buch_erstellen(test_db, hash="e1", title="Testheft (07/2017)")
    b = await buch_erstellen(test_db, hash="e2", title="Test-Heft 08_2017")
    c = await buch_erstellen(test_db, hash="e3", title="Einzelblatt (01/2018)")
    d = await buch_erstellen(test_db, hash="e4", title="Testheft Sonderheft (Basteln) - 02 2017")
    roman = await buch_erstellen(test_db, hash="e5", title="Inspektor Probe 16")
    assert await einordnen() == 3
    zeilen = {r["id"]: r for r in await test_db.fetch_all("SELECT id, sammlung_id, ausgabe_jahr, ausgabe_nr, sonderheft FROM books")}
    s = zeilen[a]["sammlung_id"]
    assert s and zeilen[b]["sammlung_id"] == s == zeilen[d]["sammlung_id"]
    assert (zeilen[d]["ausgabe_nr"], zeilen[d]["sonderheft"]) == (2, 1)
    assert zeilen[c]["sammlung_id"] is None and zeilen[roman]["sammlung_id"] is None
    z = await test_db.fetch_one("SELECT art FROM collections WHERE id = ?", (s,))
    assert z["art"] == "zeitschrift"
    neu = await buch_erstellen(test_db, hash="e6", title="TESTHEFT (09/2017)")
    assert await einordnen() == 1
    assert (await test_db.fetch_one("SELECT sammlung_id FROM books WHERE id = ?", (neu,)))["sammlung_id"] == s


async def test_jahrgaenge(client, auth_headers, test_db):
    r = await client.post("/api/collections", headers=auth_headers,
                          json={"name": "Jahrheft", "art": "zeitschrift", "folge": {"hefte_je_jahr": 4, "ab_jahr": 2020, "bis_jahr": 2021}})
    s = r.json()["id"]
    for n, (jahr, nr, sonder) in enumerate([(2020, 1, False), (2020, 3, False), (2021, 2, True)]):
        b = await buch_erstellen(test_db, hash=f"j{n}", title=f"J{n}")
        await client.patch(f"/api/books/{b}", headers=auth_headers, json={"sammlung_id": s, "ausgabe_jahr": jahr, "ausgabe_nr": nr, "sonderheft": sonder})
    j = (await client.get(f"/api/collections/{s}/jahrgaenge", headers=auth_headers)).json()
    assert [g["jahr"] for g in j["jahrgaenge"]] == [2021, 2020]
    assert j["fehlend"] == 2 + 4
    assert len(j["jahrgaenge"][0]["sonderhefte"]) == 1
    assert [bool(a["buch_ids"]) for a in j["jahrgaenge"][1]["ausgaben"]] == [True, False, True, False]
