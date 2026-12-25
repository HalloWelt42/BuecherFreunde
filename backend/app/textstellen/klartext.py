"""Die Seiten in Klartext über seine Schnittstelle für Programme (`/api/v1/programme`), angemeldet mit einem Schlüssel, den Klartext
unter "Zugang für andere Programme" vergibt (Rechte Lesen und Schreiben). Geschrieben wird nur auf die eben gelesene Fassung: Ändert
jemand die Seite gerade, liest `anhaengen` neu, und nichts geht verloren."""

from __future__ import annotations

import asyncio
import re
import time
from urllib.parse import quote

import httpx

from backend.app.ablage.wolke import _pruefung
from backend.app.core import schluessel
from backend.app.core.config import settings
from backend.app.textstellen import zitat
from backend.app.textstellen.modelle import NAME_HOECHSTENS, Zielseite

MERKEN_S = 30.0                                  # so lange gilt die Liste der Seiten, damit Tippen in der Suche nicht jedes Mal fragt
VERSUCHE = 4                                     # so oft liest `anhaengen` neu, wenn jemand die Seite gerade ändert
NAMEN = 50                                       # so viele Namen probiert eine neue Seite ("Titel 2", "Titel 3")
UNVERAENDERT = "In Klartext hat sich nichts geändert."
_VERBOTEN = re.compile(r'[\x00-\x1f\x7f/\\:*?"<>|#\[\]]+')
_FREMD = "buecherfreunde"                        # der Speicher der ausgefüllten Buchseiten: dort liegen keine Notizen


class KlartextFehler(Exception):
    """Warum es nicht ging, mit der Folge; `antwort` der Status von Klartext (None: keine Antwort)."""

    def __init__(self, meldung: str, antwort: int | None = None) -> None:
        super().__init__(meldung)
        self.meldung, self.antwort = meldung, antwort


def bereit() -> bool:
    return bool(settings.klartext_url.strip() and schluessel.lesen(schluessel.Art.KLARTEXT))


def seitenname(titel: str) -> str:
    return " ".join(_VERBOTEN.sub(" ", titel).split())[:NAME_HOECHSTENS].strip(" .~")


class Klartext:
    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport
        self._client: httpx.AsyncClient | None = None
        self._liste: tuple[float, list[Zielseite], dict[str, str]] | None = None
        self._sperre = asyncio.Lock()

    async def schliessen(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def _ruf(self, art: str, weg: str, **weiter) -> httpx.Response:
        if not bereit():
            raise KlartextFehler("Klartext ist für Textstellen nicht angeschlossen.")
        if self._client is None:
            self._client = httpx.AsyncClient(verify=_pruefung(), timeout=httpx.Timeout(20.0, connect=4.0), transport=self._transport)
        adresse = f"{settings.klartext_url.strip().rstrip('/')}/api/v1/programme/{weg}"
        try:
            r = await self._client.request(art, adresse, headers={"Authorization": f"Bearer {schluessel.lesen(schluessel.Art.KLARTEXT)}"}, **weiter)
        except httpx.HTTPError as f:
            raise KlartextFehler(f"Klartext antwortet nicht. {UNVERAENDERT}") from f
        if r.is_success:
            return r
        if r.status_code in (401, 403) or r.is_redirect:
            raise KlartextFehler(f"Klartext nimmt den Zugang von BücherFreunde nicht an. {UNVERAENDERT}", r.status_code)
        try:
            meldung = r.json().get("meldung")
        except (ValueError, AttributeError):
            meldung = None
        raise KlartextFehler(meldung if isinstance(meldung, str) and meldung else f"Klartext meldet Fehler {r.status_code}. {UNVERAENDERT}", r.status_code)

    async def probe(self) -> None:
        """Nimmt Klartext den Schlüssel an? Wirft sonst mit dem Grund."""
        await self._ruf("GET", "bereiche", timeout=5.0)

    # -- Seiten ---------------------------------------------------------------------------------------------------------------

    async def seiten(self) -> tuple[list[Zielseite], dict[str, str]]:
        """Alle Seiten, in die sich schreiben lässt, und die Namen der Bereiche je Kennung."""
        async with self._sperre:
            if self._liste is None or time.monotonic() - self._liste[0] > MERKEN_S:
                bereiche = [b for b in (await self._ruf("GET", "bereiche")).json() if b["speicher"] != _FREMD]
                baeume = await asyncio.gather(*(self._ruf("GET", f"bereiche/{quote(b['id'], safe='')}/seiten") for b in bereiche), return_exceptions=True)
                gescheitert = [x for x in baeume if isinstance(x, BaseException)]
                if gescheitert and len(gescheitert) == len(bereiche):
                    raise gescheitert[0]
                # Ein Bereich, dessen Speicher gerade nicht antwortet, fehlt; die anderen gehen weiter
                da = [(b, x) for b, x in zip(bereiche, baeume, strict=True) if isinstance(x, httpx.Response)]
                liste = [Zielseite(bereich=b["id"], bereich_name=b["name"], pfad=k["datei"], titel=k["titel"]) for b, x in da for k in _flach(x.json())]
                self._liste = (time.monotonic(), liste, {b["id"]: b["name"] for b, _ in da})
            return self._liste[1], self._liste[2]

    async def anhaengen(self, bereich: str, pfad: str, text: str) -> str:
        """Hängt ans Ende der Seite an; antwortet ihren Titel."""
        weg, params = f"bereiche/{quote(bereich, safe='')}/seite", {"pfad": pfad}
        for versuch in range(VERSUCHE):
            seite = (await self._ruf("GET", weg, params=params)).json()
            try:
                await self._ruf("PUT", weg, params=params, json={"text": zitat.angehaengt(seite["text"], text), "fassung": seite["fassung"]})
                return seite["titel"]
            except KlartextFehler as f:
                if f.antwort != 409 or versuch == VERSUCHE - 1:
                    raise
                await asyncio.sleep(0.2 * (versuch + 1))
        raise AssertionError("unerreichbar")

    async def anlegen(self, bereich: str, titel: str, text: str) -> tuple[str, str]:
        """Eine neue Seite oben im Bereich; antwortet Pfad und Titel. Gibt es den Namen schon, bekommt sie eine Zahl."""
        stamm = seitenname(titel) or "Zitate"
        for n in range(1, NAMEN + 1):
            name = stamm if n == 1 else f"{stamm} {n}"
            try:
                await self._ruf("POST", f"bereiche/{quote(bereich, safe='')}/seiten", json={"pfad": f"{name}.md", "text": f"{text}\n"})
            except KlartextFehler as f:
                if f.antwort != 409:
                    raise
                continue
            self._liste = None
            return f"{name}.md", name
        raise KlartextFehler(f'Seiten mit dem Namen "{stamm}" gibt es schon viele. Wähl einen anderen Namen. {UNVERAENDERT}')


def _flach(knoten: list[dict]) -> list[dict]:
    aus: list[dict] = []
    for k in knoten:
        if k["art"] == "seite" and str(k.get("datei") or "").lower().endswith((".md", ".markdown")):
            aus.append(k)
        aus += _flach(k.get("kinder") or [])
    return aus


klartext = Klartext()
