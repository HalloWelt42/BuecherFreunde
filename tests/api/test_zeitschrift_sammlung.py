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
