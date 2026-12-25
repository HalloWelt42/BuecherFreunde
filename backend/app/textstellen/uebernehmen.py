"""Eine Stelle aus dem Buch in eine Seite von Klartext übernehmen (HELF-685): die Auswahl der Seite, zuletzt benutzte zuerst, und das
Zitat ans Ende der Seite. Welche Seiten jemand zuletzt nahm, steht je Profil in `klartext_ziel`."""

from __future__ import annotations

from backend.app.core.database import db
from backend.app.familie import profile
from backend.app.familie.modelle import Profil
from backend.app.textstellen import zitat
from backend.app.textstellen.klartext import bereit, klartext, seitenname
from backend.app.textstellen.modelle import NeueSeite, Seitenwahl, Uebernahme, Uebernommen, Zielseite

ANZAHL = 30                                      # so viele Seiten nennt die Auswahl höchstens; Suchen findet die übrigen
ZULETZT = 20                                     # so viele benutzte Seiten merkt sich ein Profil


async def darf(p: Profil) -> bool:
    """Der Schlüssel öffnet die Notizen des Kontos, also nur für das Profil, dem es gehört."""
    return bereit() and (await profile.erste_verwaltung()).id == p.id


async def _zuletzt(profil_id: str) -> list[tuple[str, str]]:
    zeilen = await db.fetch_all("SELECT bereich, pfad FROM klartext_ziel WHERE profil_id = ? ORDER BY benutzt_am DESC, rowid DESC", (profil_id,))
    return [(z["bereich"], z["pfad"]) for z in zeilen]


async def _merken(profil_id: str, bereich: str, pfad: str) -> None:
    await db.execute("DELETE FROM klartext_ziel WHERE profil_id = ? AND bereich = ? AND pfad = ?", (profil_id, bereich, pfad))
    await db.execute("INSERT INTO klartext_ziel (profil_id, bereich, pfad) VALUES (?, ?, ?)", (profil_id, bereich, pfad))
    await db.execute("DELETE FROM klartext_ziel WHERE profil_id = ? AND rowid NOT IN "
                     "(SELECT rowid FROM klartext_ziel WHERE profil_id = ? ORDER BY benutzt_am DESC, rowid DESC LIMIT ?)", (profil_id, profil_id, ZULETZT))
    await db.commit()


async def auswahl(p: Profil, q: str, buchtitel: str) -> Seitenwahl:
    seiten, bereiche = await klartext.seiten()
    zuletzt = await _zuletzt(p.id)
    rang = {ziel: n for n, ziel in enumerate(zuletzt)}
    woerter = q.casefold().split()

    def ordnung(s: Zielseite) -> tuple[int, int, str]:
        vorn = 0 if woerter and s.titel.casefold().startswith(woerter[0]) else 1
        return rang.get((s.bereich, s.pfad), len(rang)), vorn, s.titel.casefold()

    passend = sorted((s for s in seiten if all(w in f"{s.titel} {s.bereich_name}".casefold() for w in woerter)), key=ordnung)
    bereich = next((b for b, _ in zuletzt if b in bereiche), next(iter(bereiche), ""))
    neu = NeueSeite(bereich=bereich, bereich_name=bereiche[bereich], titel=seitenname(q) or seitenname(buchtitel) or "Zitate") if bereich else None
    return Seitenwahl(seiten=passend[:ANZAHL], neu=neu)


async def uebernehmen(p: Profil, buch: int, titel: str, u: Uebernahme, basis: str) -> Uebernommen:
    text = zitat.markdown(u.text, titel, zitat.ort(u.stelle, u.prozent), basis.rstrip("/") + zitat.weg(buch, u.stelle))
    if u.pfad:
        pfad, name = u.pfad, await klartext.anhaengen(u.bereich, u.pfad, text)
    else:
        pfad, name = await klartext.anlegen(u.bereich, u.titel or titel, text)
    await _merken(p.id, u.bereich, pfad)
    return Uebernommen(titel=name)
