"""Eine Frage an ein Buch stellen, beantworten, auflisten, löschen. Beantwortet wird im Hintergrund: die Suche nach Bedeutung
(services/bedeutung.py) holt die nächsten Stellen des Buchs, die KI (services/ki.py, Anweisung `buchfrage` aus ai_prompts)
antwortet nur aus ihnen und nennt ihre Nummern. Die Liste fragt nach, bis keine Frage mehr läuft."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid

from backend.app.buchfragen.modelle import Beleg, Buchfrage
from backend.app.core.config import settings
from backend.app.core.database import db
from backend.app.services import bedeutung
from backend.app.services.ki import ki

logger = logging.getLogger("buecherfreunde.buchfragen")
ANWEISUNG = "buchfrage"
NEUSTART = "Durch einen Neustart unterbrochen; die Frage läuft neu"
_laufend: set[asyncio.Task] = set()


class Gescheitert(Exception):
    """Warum es keine Antwort gibt, in Klartext."""


def _aus(z: dict) -> Buchfrage:
    return Buchfrage(**{**z, "belege": json.loads(z["belege"] or "[]")})


async def liste(profil_id: str, buch: int) -> list[Buchfrage]:
    """Die Fragen dieses Profils an das Buch, die neueste zuerst."""
    zeilen = await db.fetch_all("SELECT * FROM buch_frage WHERE profil_id = ? AND book_id = ? ORDER BY gestellt_am DESC, rowid DESC",
                                (profil_id, buch))
    return [_aus(z) for z in zeilen]


async def stellen(profil_id: str, buch: int, frage: str) -> Buchfrage:
    """Legt die Frage an und beantwortet sie im Hintergrund; gibt sie mit Stand `laeuft`."""
    nr = str(uuid.uuid4())
    await db.execute("INSERT INTO buch_frage (id, profil_id, book_id, frage) VALUES (?, ?, ?, ?)", (nr, profil_id, buch, " ".join(frage.split())))
    await db.commit()
    _anstossen(nr)
    return _aus(await db.fetch_one("SELECT * FROM buch_frage WHERE id = ?", (nr,)))


async def loeschen(profil_id: str, buch: int, nr: str) -> bool:
    c = await db.execute("DELETE FROM buch_frage WHERE id = ? AND profil_id = ? AND book_id = ?", (nr, profil_id, buch))
    await db.commit()
    return c.rowcount > 0


async def nach_neustart() -> None:
    """Fragen, die beim Beenden noch liefen, laufen neu."""
    for z in await db.fetch_all("SELECT id FROM buch_frage WHERE stand = 'laeuft'"):
        logger.info("Frage %s: %s", z["id"], NEUSTART)
        _anstossen(z["id"])


def _anstossen(nr: str) -> None:
    t = asyncio.create_task(_beantworten(nr))
    _laufend.add(t)
    t.add_done_callback(_laufend.discard)


def stellentext(frage: str, titel: str, autor: str, treffer: list[dict]) -> str:
    """Was die KI liest: das Buch, die Frage und die Stellen mit Nummer und Seite."""
    teile = [f"Buch: {titel}" + (f" von {autor}" if autor else ""), f"Frage: {frage}", "", "Stellen:"]
    for n, t in enumerate(treffer, 1):
        seite = t.get("gedruckt") or t.get("seite")
        teile.append(f"[{n}]" + (f" (Seite {seite})" if seite else "") + f" {t['text']}")
    return "\n".join(teile)


async def _antwort(frage: str, buch: int) -> tuple[str, list[Beleg], str]:
    """Antwort, Belege und Modell; wirft Gescheitert mit Grund."""
    angaben = await db.fetch_one("SELECT title, author FROM books WHERE id = ?", (buch,))
    if angaben is None:
        raise Gescheitert("Das Buch gibt es nicht mehr")
    gefunden = await bedeutung.suchen(frage, settings.buchfrage_stellen, buch, mit_text=True)
    if not gefunden["verfuegbar"]:
        raise Gescheitert(gefunden["grund"] or "Die Suche nach Bedeutung ist gerade nicht da")
    treffer = gefunden["treffer"]
    if not treffer:
        raise Gescheitert("Im Buch fand sich keine Stelle dazu; ist es schon eingebettet?")
    anweisung = await db.fetch_one("SELECT * FROM ai_prompts WHERE schluessel = ? AND aktiv = 1", (ANWEISUNG,))
    if anweisung is None:
        raise Gescheitert("Die Anweisung \"Frage an ein Buch\" ist in den Einstellungen abgeschaltet")
    modell = await ki.fuer()
    text = await ki.antwort(anweisung["system_prompt"], stellentext(frage, angaben["title"], angaben["author"] or "", treffer),
                            titel=f"Frage an das Buch {angaben['title']}"[:120], temperature=anweisung["temperatur"],
                            max_tokens=anweisung["max_tokens"], geduld=True)
    belege = [Beleg(nr=n, seite=t.get("seite"), gedruckt=t.get("gedruckt") or "", auszug=t["auszug"], naehe=t.get("naehe") or "")
              for n, t in enumerate(treffer, 1)]
    return text.strip(), belege, modell


async def _beantworten(nr: str) -> None:
    z = await db.fetch_one("SELECT frage, book_id FROM buch_frage WHERE id = ?", (nr,))
    if z is None:
        return
    try:
        text, belege, modell = await _antwort(z["frage"], z["book_id"])
    except Gescheitert as g:
        await _setzen(nr, stand="fehler", grund=str(g))
    except Exception as f:                       # jede Störung der KI oder des Fundus steht als Grund an der Frage
        logger.warning("Frage %s: %s", nr, f)
        await _setzen(nr, stand="fehler", grund=str(f) or f.__class__.__name__)
    else:
        await _setzen(nr, stand="fertig", antwort=text, belege=json.dumps([b.model_dump() for b in belege], ensure_ascii=False), modell=modell)


async def _setzen(nr: str, **werte: str) -> None:
    """Schreibt nur, wenn es die Frage noch gibt (sie kann gelöscht sein, während sie lief)."""
    await db.execute(f"UPDATE buch_frage SET {', '.join(f'{k} = ?' for k in werte)} WHERE id = ?", (*werte.values(), nr))
    await db.commit()
