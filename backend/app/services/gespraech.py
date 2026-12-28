"""Gespräch über ein Buch oder eine Stelle (BF-158): die KI der Leitstelle antwortet, auf Wunsch aus Stellen der eigenen
Bücher, die die Suche nach Bedeutung findet. Der Server merkt sich nichts: das Fenster schickt den Verlauf mit, die Antwort
kommt als Strom, und schließt der Mensch ihn, endet auch die Arbeit in der Leitstelle.

Bis 0.76 lag das Gespräch in einer eigenen Anwendung; seit es die nicht mehr gibt, antwortet BücherFreunde selbst."""

from __future__ import annotations

import json
import re
from collections.abc import AsyncIterator
from typing import Literal

from appkern.leitstelle import Ende, Nachricht, Stueck, Wartet
from pydantic import BaseModel, Field

from backend.app.core.config import settings
from backend.app.core.database import db
from backend.app.familie import sichtbar
from backend.app.familie.sichtbar import Sicht
from backend.app.services import bedeutung
from backend.app.services.ki import KiFehler, ki

ANWEISUNG = "gespraech"
FRAGE_HOECHSTENS, STELLE_HOECHSTENS, ANTWORT_HOECHSTENS, VERLAUF_HOECHSTENS = 8_000, 12_000, 40_000, 200
SUCHTEXT_HOECHSTENS = 900                      # so viel von Frage und Stelle geht in die Suche nach Bedeutung
_NUMMERN = re.compile(r"\[(\d{1,2})\]")
LAENGE = "length"                              # so nennt die Leitstelle ein Ende an der Längengrenze

Quelle = Literal["stelle", "buch", "buecher"]


class Stelle(BaseModel):
    """Worauf sich die Frage bezieht; `text` ist das im Buch Gewählte."""

    buch: int | None = None
    seite: int | None = None
    text: str = Field("", max_length=STELLE_HOECHSTENS)


class Runde(BaseModel):
    """Eine frühere Frage mit ihrer Antwort."""

    frage: str = Field(max_length=FRAGE_HOECHSTENS)
    stelle: str = Field("", max_length=STELLE_HOECHSTENS)
    antwort: str = Field("", max_length=ANTWORT_HOECHSTENS)


class Frage(BaseModel):
    frage: str = Field("", max_length=FRAGE_HOECHSTENS)
    stelle: Stelle = Stelle()
    verlauf: list[Runde] = Field(default_factory=list, max_length=VERLAUF_HOECHSTENS)
    quelle: Quelle = "buch"             # woraus er antwortet: nur aus der Stelle, aus diesem Buch oder aus allen Büchern


class Beleg(BaseModel):
    nummer: int
    buch: int
    titel: str
    seite: int | None = None            # Seite der Datei, dorthin springt der Link
    gedruckt: str = ""                  # wie sie im Buch steht
    stelle: str = ""                    # Wortlaut, an dem der Leser die Stelle findet
    format: str = ""                    # nur ein PDF hat feste Seiten


async def _angaben(buch: int | None) -> tuple[str, str]:
    z = await db.fetch_one("SELECT title, author FROM books WHERE id = ?", (buch,)) if buch else None
    return (z["title"], z["author"] or "") if z else ("", "")


def _zitat(text: str) -> str:
    return "\n".join("> " + z for z in text.strip().splitlines())


def wortlaut(f: Frage, titel: str, autor: str, treffer: list[dict]) -> str:
    """Was die KI zu lesen bekommt: woher die Stelle ist, die Stelle, gefundene Stellen mit Nummer, die Frage."""
    teile: list[str] = []
    if titel:
        teile.append(f"Buch: \"{titel}\"" + (f" von {autor}" if autor else "") + (f", Seite {f.stelle.seite}" if f.stelle.seite else ""))
    if f.stelle.text.strip():
        teile.append("Gewählte Stelle:\n" + _zitat(f.stelle.text))
    if treffer:
        zeilen = []
        for n, t in enumerate(treffer, 1):
            seite = t.get("gedruckt") or (t.get("seite") if t.get("format") == "pdf" else None)      # sonst zählt sie nur Abschnitte der Datei
            zeilen.append(f"[{n}] \"{t['titel']}\"" + (f", Seite {seite}" if seite else "") + f": {t['text']}")
        teile.append("Stellen aus den Büchern:\n" + "\n".join(zeilen))
    teile.append("Frage: " + (f.frage.strip() or ("Erkläre mir diese Stelle." if f.stelle.text.strip() else "Worum geht es in diesem Buch?")))
    return "\n\n".join(teile)


def _verlauf(runden: list[Runde]) -> list[Nachricht]:
    """Die letzten Runden; ihre Belegnummern fallen weg, sonst meinte [2] eine Stelle, die jetzt eine andere ist."""
    aus: list[Nachricht] = []
    for r in [r for r in runden if r.antwort.strip()][-settings.gespraech_runden:]:
        stelle = f"Gewählte Stelle:\n{_zitat(r.stelle)}\n\n" if r.stelle.strip() else ""
        aus += [Nachricht(rolle="user", inhalt=stelle + r.frage), Nachricht(rolle="assistant", inhalt=_NUMMERN.sub("", r.antwort).strip())]
    return aus


async def _stellen(f: Frage, sicht: Sicht) -> tuple[list[dict], str]:
    """Stellen zur Frage, nur aus Büchern, die das Profil sieht; dazu der Grund, wenn es keine gibt."""
    zuvor = f.verlauf[-1].frage if f.verlauf and not f.stelle.text.strip() else ""      # "Und warum?" allein fände nichts
    suchtext = " ".join(f"{zuvor} {f.frage} {f.stelle.text}".split())[:SUCHTEXT_HOECHSTENS]
    gefunden = await bedeutung.suchen(suchtext, settings.buchfrage_stellen, f.stelle.buch if f.quelle == "buch" else None, mit_text=True)
    if not gefunden["verfuegbar"]:
        return [], gefunden["grund"] or "Die Suche nach Bedeutung ist gerade nicht da"
    sieht = set(await sichtbar.nur_sichtbare(sicht, [t["buch_id"] for t in gefunden["treffer"]]))
    treffer = [t for t in gefunden["treffer"] if t["buch_id"] in sieht]
    return treffer, "" if treffer else "In den Büchern fand sich keine Stelle dazu"


def belege(antwort: str, treffer: list[dict]) -> list[Beleg]:
    """Nur die Stellen, deren Nummer in der Antwort steht."""
    genannt = {int(n) for n in _NUMMERN.findall(antwort)}
    return [Beleg(nummer=n, buch=t["buch_id"], titel=t["titel"], seite=t.get("seite"), gedruckt=t.get("gedruckt") or "",
                  stelle=t.get("stelle") or "", format=t.get("format") or "")
            for n, t in enumerate(treffer, 1) if n in genannt]


def _zeile(art: str, **inhalt) -> bytes:
    return json.dumps({"art": art, **inhalt}, ensure_ascii=False).encode() + b"\n"


async def antworten(f: Frage, sicht: Sicht) -> AsyncIterator[bytes]:
    """Zeilen, je ein JSON: `stand` (was gerade geschieht), `text` (ein Stück der Antwort), zuletzt `ende` (fehler, belege, hinweis)."""
    text, treffer, hinweis = "", [], ""
    try:
        if f.quelle != "stelle":
            yield _zeile("stand", text="Sucht in den Büchern")
            treffer, hinweis = await _stellen(f, sicht)
        if hinweis and not f.stelle.text.strip() and not f.verlauf:       # ganz ohne Grundlage gäbe es nur Erfundenes
            yield _zeile("ende", fehler=hinweis, belege=[], hinweis="")
            return
        anweisung = await db.fetch_one("SELECT * FROM ai_prompts WHERE schluessel = ? AND aktiv = 1", (ANWEISUNG,))
        if anweisung is None:
            raise KiFehler("Die Anweisung \"Gespräch über eine Stelle\" ist in den Einstellungen abgeschaltet", "abgelehnt")
        yield _zeile("stand", text="Denkt nach")
        titel, autor = await _angaben(f.stelle.buch)
        nachrichten = [Nachricht(rolle="system", inhalt=anweisung["system_prompt"]), *_verlauf(f.verlauf),
                       Nachricht(rolle="user", inhalt=wortlaut(f, titel, autor, treffer))]
        async for e in ki.strom(nachrichten, titel=f"Gespräch: {titel or 'eigene Bücher'}"[:120], prioritaet="hoch",
                                temperature=anweisung["temperatur"], max_tokens=anweisung["max_tokens"]):
            if isinstance(e, Stueck):
                text += e.text
                yield _zeile("text", text=e.text)
            elif isinstance(e, Wartet):
                yield _zeile("stand", text=f"Wartet: {e.grund}")
            elif isinstance(e, Ende):
                if e.abgebrochen:
                    raise KiFehler("In der Leitstelle abgebrochen", "einzeln")
                if e.ende == LAENGE:
                    hinweis = "Die Antwort endet an der eingestellten Längengrenze"
        if not text.strip():
            raise KiFehler("Die KI hat keine Antwort geschrieben", "einzeln")
    except KiFehler as g:
        yield _zeile("ende", fehler=g.grund, belege=[], hinweis="")
    else:
        yield _zeile("ende", fehler="", belege=[b.model_dump() for b in belege(text, treffer)], hinweis=hinweis)
